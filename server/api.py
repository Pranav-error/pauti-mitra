"""HTTP API for the officer PWA. Every case route checks the session, the role and the officer's villages."""
import inspect
import logging
from pathlib import Path
from datetime import timedelta

import sqlalchemy as sa
from fastapi import Body, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from server import admin, auth, db, jobs, lyzr, whatsapp
from server.adapters import build
from server.cases import CaseNotFound, CaseService

log = logging.getLogger("pauti")

ACTIONS = {"consent": "consent", "family": "record_family", "land": "find_land", "blockers": "check_blockers",
           "heirs": "compute_heirs", "readback": "read_back", "confirm": "confirm", "papers": "make_papers",
           "visit-done": "mark_visit_done", "track": "track", "forget": "forget"}
WRITERS = {"operator", "officer", "admin"}
STATIC = Path(__file__).resolve().parent / "static"
CSP = "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'"


def _params(method):
    sig = inspect.signature(method.__wrapped__)   # the undecorated fn(self, c, actor, cid, ...)
    names = list(sig.parameters)[4:]
    required = {p for p in names if sig.parameters[p].default is inspect.Parameter.empty}
    return set(names), required


def create_app(settings, adapters=None) -> FastAPI:
    app = FastAPI(title="Pauti Mitra", docs_url=None, redoc_url=None)
    engine = db.connect(settings.database_url)
    service = CaseService(engine, adapters or build(settings), settings)
    app.state.engine, app.state.service, app.state.settings = engine, service, settings
    logins, calls = auth.LoginLimiter(5, 900), auth.LoginLimiter(120, 60)

    wa_ready, wa_start = whatsapp.mount(app, service, settings)
    if wa_ready:
        service.adapters.messaging = whatsapp.WhatsAppMessaging(whatsapp.Graph(settings.wa_token, settings.wa_phone_id))
        app.router.add_event_handler("startup", wa_start)
    if settings.jobs:
        app.router.add_event_handler("startup", lambda: jobs.start_scheduler(service, service.adapters, settings))

    @app.exception_handler(Exception)
    async def crash(request, exc):
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse({"error": "internal error"}, status_code=500)

    def user(request: Request):
        uid = auth.read_token(request.cookies.get(auth.COOKIE, ""), settings.secret_key)
        u = auth.get_user(engine, uid) if uid else None
        if not u:
            raise HTTPException(401, "log in")
        if not calls.allowed(u["id"]):
            raise HTTPException(429, "too many requests")
        calls.fail(u["id"])   # counts every call
        if request.method == "POST" and u["role"] not in WRITERS:
            raise HTTPException(403, "read-only role")
        u["villages"] = auth.villages_for(engine, u)
        return u

    def actor(u):
        return f"user:{u['id']}"

    def visible(u, village_code):
        return u["villages"] is None or village_code in u["villages"]

    def own_case(u, cid):
        try:
            v = service.case_view(cid)
        except CaseNotFound:
            raise HTTPException(404, "not found") from None
        if not visible(u, v["village_code"]):
            raise HTTPException(404, "not found")   # 404, not 403: don't confirm another village's case exists
        return v

    def reply(out):
        if isinstance(out, dict) and "error" in out:
            e = out["error"]
            return JSONResponse(out, status_code=422 if e.startswith(("names must be unique", "bad ")) else 409)
        return out

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    class NoCacheStatic(StaticFiles):
        """Always revalidate (the ETag makes that cheap): without this a phone kept an old stylesheet for hours next to a new page."""
        async def get_response(self, path, scope):
            r = await super().get_response(path, scope)
            r.headers["Cache-Control"] = "no-cache"
            return r

    app.mount("/static", NoCacheStatic(directory=STATIC), name="static")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html", headers={"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                                                           "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache"})

    @app.get("/sw.js")
    def service_worker():   # served from / so it may control the whole app
        return FileResponse(STATIC / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @app.get("/api/public-config")
    def public_config():
        return {"demo": settings.adapters == "demo"}

    @app.post("/api/login")
    def login(request: Request, response: Response, body: dict = Body(...)):
        phone, pw = str(body.get("phone", "")), str(body.get("password", ""))
        key = f"{phone}|{request.client.host if request.client else ''}"
        if not logins.allowed(key):
            raise HTTPException(429, "too many attempts, wait 15 minutes")
        u = auth.login(engine, phone, pw)
        if not u:
            logins.fail(key)
            raise HTTPException(401, "wrong phone or password")
        logins.reset(key)
        secure = request.url.hostname not in ("localhost", "127.0.0.1", "testserver")
        response.set_cookie(auth.COOKIE, auth.make_token(u["id"], settings.secret_key), httponly=True, samesite="lax",
                            secure=secure, max_age=43200)
        return {"id": u["id"], "name": u["name"], "role": u["role"]}

    @app.post("/api/logout")
    def logout(response: Response):
        response.delete_cookie(auth.COOKIE)
        return {"ok": True}

    @app.get("/api/me")
    def me(u=Depends(user)):
        return {**u, "villages": sorted(u["villages"]) if u["villages"] is not None else None,
                "demo": settings.adapters == "demo"}

    @app.get("/api/worklist")
    def worklist(village: str | None = None, stage: str | None = None, u=Depends(user)):
        w, c = db.worklist_items, db.cases
        q = sa.select(w, c.c.stage, c.c.review_reason).select_from(w.outerjoin(c, w.c.case_id == c.c.id)).order_by(w.c.id)
        if u["villages"] is not None:
            q = q.where(w.c.village_code.in_(u["villages"]))
        if village:
            q = q.where(w.c.village_code == village)
        if stage:
            q = q.where(c.c.stage == stage)
        with engine.connect() as cn:
            rows = [dict(r) for r in cn.execute(q).mappings()]
        for r in rows:
            r["created_at"] = str(r["created_at"])
        return {"items": rows}

    @app.post("/api/worklist/import")
    async def import_worklist(file: UploadFile = File(...), u=Depends(user)):
        if u["role"] != "admin":
            raise HTTPException(403, "admin only")
        try:
            return {"imported": admin.import_worklist(engine, await file.read())}
        except (ValueError, UnicodeDecodeError) as e:
            return JSONResponse({"error": str(e)}, status_code=422)

    @app.post("/api/cases")
    def create_case(body: dict = Body(default={}), u=Depends(user)):
        wid, village = body.get("worklist_item_id"), body.get("village_code")
        if wid is not None:
            with engine.connect() as cn:
                item = cn.execute(sa.select(db.worklist_items).where(db.worklist_items.c.id == wid)).mappings().first()
            if not item or not visible(u, item["village_code"]):
                raise HTTPException(404, "not found")
            village = None   # the item's own village is used
        else:
            if village is None and u["villages"] and len(u["villages"]) == 1:
                village = next(iter(u["villages"]))
            if not visible(u, village):
                raise HTTPException(422, "village_code must be one of your villages")
        return service.create(actor(u), worklist_item_id=wid, village_code=village)

    def audit_read(u, cid, action):
        with engine.begin() as cn:
            cn.execute(db.audit_log.insert().values(actor=actor(u), case_id=cid, action=action, detail="ok"))

    @app.get("/api/cases/{cid}")
    def get_case(cid: int, u=Depends(user)):
        v = own_case(u, cid)
        audit_read(u, cid, "view")   # the spec asks for who viewed, not only who changed
        return v

    @app.get("/api/cases/{cid}/pack")
    def pack(cid: int, u=Depends(user)):
        own_case(u, cid)
        audit_read(u, cid, "download_pack")
        try:
            data = service.pack_bytes(cid)
        except FileNotFoundError:
            raise HTTPException(404, "no pack yet") from None
        return Response(data, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="pauti-pack-{cid}.pdf"'})

    @app.get("/api/cases/{cid}/audit")
    def audit(cid: int, u=Depends(user)):
        own_case(u, cid)
        a = db.audit_log
        with engine.connect() as cn:
            return [{"at": r.at.isoformat(timespec="seconds") + "Z", "actor": r.actor, "action": r.action, "detail": r.detail}
                    for r in cn.execute(sa.select(a).where(a.c.case_id == cid).order_by(a.c.id))]

    @app.post("/api/cases/{cid}/{action}")
    def act(cid: int, action: str, body: dict = Body(default={}), u=Depends(user)):
        if action not in ACTIONS:
            raise HTTPException(404, "unknown action")
        own_case(u, cid)
        method = getattr(service, ACTIONS[action])
        allowed, required = _params(method)
        extra, missing = set(body) - allowed, required - set(body)
        if extra or missing:
            return JSONResponse({"error": f"bad fields: unknown {sorted(extra)}, missing {sorted(missing)}"}, status_code=422)
        return reply(method(actor(u), cid, **body))

    @app.get("/api/faq")
    def faq(u=Depends(user)):
        return [{"id": f["id"], "q_en": f["q_en"], "q_kn": f["q_kn"]} for f in lyzr.FAQ]

    @app.post("/api/ask")
    def ask(body: dict = Body(...), u=Depends(user)):
        if "id" in body:   # a tapped common question
            r = service.process_helper.answer_id(body["id"])
            if r is None:
                return JSONResponse({"error": "unknown question"}, status_code=422)
            return with_audio(r)
        q = body.get("question")
        if not isinstance(q, str) or not q.strip():
            return JSONResponse({"error": "bad question"}, status_code=422)
        return with_audio(service.process_helper.ask(q))

    def with_audio(r):
        return {**r, "audio_url": f"/api/ask/audio/{r['id'] or 'fallback'}"}

    @app.post("/api/ask/voice")
    async def ask_voice(audio: UploadFile = File(...), u=Depends(user)):
        data = await audio.read(2_000_001)
        if len(data) > 2_000_000:
            return JSONResponse({"error": "recording too long"}, status_code=413)
        h = service.process_helper
        try:
            heard = await run_in_threadpool(h.listen, data, audio.filename or "q.webm") if h.ready else ""
        except Exception:  # noqa: BLE001 - speech service down: same as not heard
            log.exception("speech to text failed")
            heard = ""
        r = await run_in_threadpool(h.ask, heard) if heard else dict(lyzr.FALLBACK)
        return {**with_audio(r), "transcript": heard}

    @app.get("/api/ask/audio/{key}")
    def ask_audio(key: str, u=Depends(user)):
        try:
            path = service.process_helper.speech(key)
        except Exception:  # noqa: BLE001 - speech service down: the text is still on screen
            log.exception("text to speech failed")
            raise HTTPException(503, "speech unavailable")
        if path is None:
            raise HTTPException(404, "no such answer")
        return FileResponse(path, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/api/dashboard")
    def dashboard(u=Depends(user)):
        if u["role"] not in ("supervisor", "admin"):
            raise HTTPException(403, "supervisors only")
        c = db.cases
        with engine.connect() as cn:
            by = {}
            for v, st, n in cn.execute(sa.select(c.c.village_code, c.c.stage, sa.func.count()).group_by(c.c.village_code, c.c.stage)):
                by.setdefault(v or "unknown", {})[st] = n
            old = cn.execute(sa.select(sa.func.count()).select_from(c).where(
                c.c.stage != "done", c.c.created_at < db.now() - timedelta(days=30))).scalar()
            review = {r: n for r, n in cn.execute(sa.select(c.c.review_reason, sa.func.count())
                                                  .where(c.c.review_reason.is_not(None)).group_by(c.c.review_reason))}
            q = db.unanswered.c.question
            unanswered = [{"question": t, "count": n} for t, n in cn.execute(
                sa.select(q, sa.func.count().label("n")).group_by(q).order_by(sa.desc("n"), q).limit(50))]
        return {"by_village_stage": by, "older_than_30_days": old, "needs_review": review, "unanswered": unanswered}

    return app
