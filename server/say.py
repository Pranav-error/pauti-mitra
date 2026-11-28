"""Kannada sentences written by code. The model reads them out verbatim; it never words facts itself."""
import papers


CHECK_KN = {"Pending revenue court case": "ಕಂದಾಯ ನ್ಯಾಯಾಲಯದಲ್ಲಿ ಪ್ರಕರಣ", "Transfer already in progress": "ಈಗಾಗಲೇ ನಡೆಯುತ್ತಿರುವ ಖಾತೆ ಬದಲಾವಣೆ",
            "e-Pouthi application already filed": "ಈಗಾಗಲೇ ಸಲ್ಲಿಸಿದ ಇ-ಪೌತಿ ಅರ್ಜಿ", "Government land": "ಸರ್ಕಾರಿ ಜಮೀನು"}
STATUS_SAY = {"green": "ಇಲ್ಲ. ಸಮಸ್ಯೆ ಇಲ್ಲ.", "red": "ಇದೆ. ಇದು ತಡೆ ಆಗಬಹುದು.", "amber": "ಇರಬಹುದು. ಗ್ರಾಮ ಆಡಳಿತ ಅಧಿಕಾರಿ ಬಳಿ ಖಚಿತಪಡಿಸಿ.",
              "unknown": "ಪರಿಶೀಲಿಸಲು ಆಗಲಿಲ್ಲ (ವೆಬ್‌ಸೈಟ್ ಸಮಸ್ಯೆ). ನಂತರ ಮತ್ತೆ ನೋಡುತ್ತೇವೆ."}


def say_blockers(bs):
    """Code writes the sentence; the model only reads it out (it once turned a green check into 'a case is pending')."""
    return " ".join(f"{CHECK_KN.get(b['check'], b['check'])}: {STATUS_SAY.get(b['status'], b['status'])}" for b in bs)


def say_heirs(hs, relinquish=()):
    parts = [f"{h['name']} ({papers._rel_kn(h['relation'])}): {h['share']} ಭಾಗ" for h in hs]
    out = "ಕಾನೂನು ಪ್ರಕಾರ ವಾರಸುದಾರರು: " + ", ".join(parts) + ". ಎಲ್ಲರ ಹೆಸರೂ ಮೊದಲು ಆರ್‌ಟಿಸಿಗೆ ಜಂಟಿಯಾಗಿ ಸೇರುತ್ತದೆ."
    for n in relinquish:
        out += (f" {n} ಅವರ ಹೆಸರು ಕೂಡ ಮೊದಲು ಸೇರುತ್ತದೆ; ನಂತರ ಅವರೇ ಬಯಸಿದರೆ ಮಾತ್ರ ನೋಂದಾಯಿತ ಬಿಡುಗಡೆ ಪತ್ರದಿಂದ ಪಾಲು ಬಿಡಬಹುದು.")
    return out
