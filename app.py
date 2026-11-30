"""CivicLens Voice: backend. No API keys, no external services. All data is synthetic."""
import difflib
import re
import time
import unicodedata
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static")

# Eight demo wards, each matched by landmark words in English, Hindi and Kannada.
WARDS = {
    "Koramangala": ["koramangala", "koramangla", "ಕೋರಮಂಗಲ", "ಕೋರಮಂಗಳ", "कोरमंगला", "कोरामंगला", "कोरमंगल"],
    "Indiranagar": ["indiranagar", "ಇಂದಿರಾನಗರ", "इंदिरानगर"],
    "Jayanagar": ["jayanagar", "ಜಯನಗರ", "जयनगर", "जयानगर"],
    # Demo shortcut: speech engines often write "HSR" as "S R" or only "layout".
    "HSR Layout": ["hsr", "ಎಚ್ಎಸ್ಆರ್", "ಸಾರ್ ಲೇಔಟ್", "ಲೇಔಟ್", "एचएसआर", "लेआउट", "layout"],
    "Whitefield": ["whitefield", "ವೈಟ್ಫೀಲ್ಡ್", "व्हाइटफील्ड", "वाइटफील्ड"],
    "Malleshwaram": ["malleshwaram", "malleswaram", "ಮಲ್ಲೇಶ್ವರ", "मल्लेश्वरम", "मलेश्वरम"],
    # Demo shortcut: Hindi recognisers often hear "Basavanagudi" as just "gudi".
    "Basavanagudi": ["basavanagudi", "basavangudi", "ಬಸವನಗುಡಿ", "ಬಸವನಗುಡ", "बसवनगुड़ी", "बसवनगुडी", "गुड़ी", "गुडी"],
    "Yelahanka": ["yelahanka", "ಯಲಹಂಕ", "येलहंका", "यलहंका"],
}
ISSUES = {
    "Garbage": ["garbage", "trash", "waste", "dirty", "kasa", "kachra", "कचरा", "कूड़ा", "गंदगी", "ಕಸ"],
    "Streetlight": ["streetlight", "street light", "light", "lamp", "batti", "बत्ती", "लाइट", "ದೀಪ", "ಲೈಟ್"],
    "Pothole": ["pothole", "gadda", "gadde", "gaddha", "gundi", "crater", "road", "rasta", "गड्ढा", "गड्ढे",
                "सड़क", "रास्ता", "रोड", "ಗುಂಡಿ", "ರಸ್ತೆ", "ರೋಡ್"],
}
YES = ["yes", "yeah", "haan", "han", "ok", "okay", "sari", "howdu", "हाँ", "हां", "ಹೌದು", "ಸರಿ"]
NO = ["no", "nahi", "nahin", "illa", "नहीं", "नही", "ಇಲ್ಲ"]

TICKETS = []


def lang_of(text):
    if re.search(r"[\u0C80-\u0CFF]", text):
        return "kn"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    return "en"


def clean(t):
    """Same Unicode form for speech text and keywords; drops invisible joiners some engines omit."""
    return unicodedata.normalize("NFC", t).lower().replace("\u200c", "").replace("\u200d", "")


def norm(t):
    return re.sub(r"[\s\-_.,]+", "", clean(t))


def find(table, text, fuzzy=False):
    """Exact match first (spaces ignored), then close spellings for ward names."""
    raw, flat = clean(text), norm(text)
    for key, words in table.items():
        hit = next((w for w in words if clean(w) in raw or norm(w) in flat), None)
        if hit:
            return key, hit
    if fuzzy:
        toks = [t for t in re.split(r"[\s,.!?\u0964]+", raw) if len(t) > 4]
        for key, words in table.items():
            for w in words:
                if len(clean(w)) > 5 and difflib.get_close_matches(clean(w), toks, n=1, cutoff=0.82):
                    return key, w + " (close spelling)"
    return None, None


def log(ticket, event):
    ticket["log"].append({"t": time.strftime("%H:%M:%S"), "event": event})


def new_ticket(issue, ward, text, lang, status="open", claims=0, denied=0, synthetic=False):
    t = {"id": f"CL-{1001 + len(TICKETS)}", "issue": issue, "ward": ward, "text": text,
         "lang": lang, "reports": 1, "status": status, "claims": claims,
         "denied": denied, "evidence": None, "synthetic": synthetic, "log": []}
    log(t, "Complaint filed" if not synthetic else "Synthetic demo ticket")
    TICKETS.append(t)
    return t


def seed():
    rows = [("Pothole", "Jayanagar", "verified", 1, 0), ("Garbage", "Jayanagar", "verified", 1, 0),
            ("Pothole", "Indiranagar", "verified", 1, 0), ("Streetlight", "Indiranagar", "reopened", 1, 1),
            ("Pothole", "HSR Layout", "reopened", 2, 2), ("Garbage", "Whitefield", "verified", 1, 0),
            ("Pothole", "Whitefield", "reopened", 1, 1), ("Pothole", "Malleshwaram", "open", 0, 0),
            ("Garbage", "Basavanagudi", "open", 0, 0), ("Streetlight", "Yelahanka", "open", 0, 0)]
    for issue, ward, status, claims, denied in rows:
        new_ticket(issue, ward, "synthetic demo complaint", "en", status, claims, denied, True)


def ward_stats():
    out = []
    for ward in WARDS:
        ts = [t for t in TICKETS if t["ward"] == ward]
        claims = sum(t["claims"] for t in ts)
        verified = sum(1 for t in ts if t["status"] == "verified")
        denied = sum(t["denied"] for t in ts)
        score = round(100 * verified / claims) if claims else None
        out.append({"ward": ward, "claims": claims, "verified": verified, "denied": denied, "score": score})
    return sorted(out, key=lambda w: (w["score"] is None, -(w["score"] or 0)))


def get(tid):
    return next((t for t in TICKETS if t["id"] == tid), None)


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/api/state")
def state():
    return jsonify(tickets=list(reversed(TICKETS)), wards=ward_stats())


@app.post("/api/parse")
def parse():
    d = request.json or {}
    best = None
    for text in [d.get("text", "")] + [x for x in d.get("alternatives", []) if x]:
        issue, iw = find(ISSUES, text)
        ward, ww = find(WARDS, text, fuzzy=True)
        score = (issue is not None) + (ward is not None)
        if best is None or score > best[0]:
            best = (score, text, issue, iw, ward, ww)
        if score == 2:
            break
    score, text, issue, iw, ward, ww = best
    return jsonify(text=text, lang=lang_of(text), issue=issue, ward=ward, confidence=score / 2,
                   matched={"issue_word": iw, "landmark_word": ww})


@app.post("/api/yesno")
def yesno():
    words = [w for w in re.split(r"[\s,.!?।]+", (request.json or {}).get("text", "").lower()) if w]
    ans = "no" if any(w in NO for w in words) else "yes" if any(w in YES for w in words) else None
    return jsonify(answer=ans)


@app.post("/api/tickets")
def create():
    d = request.json or {}
    if d.get("issue") not in ISSUES or d.get("ward") not in WARDS:
        return jsonify(error="issue and ward are required"), 400
    dup = next((t for t in TICKETS if t["issue"] == d["issue"] and t["ward"] == d["ward"]
                and t["status"] in ("open", "reopened")), None)
    if dup:
        dup["reports"] += 1
        log(dup, "Duplicate report merged")
        return jsonify(dup)
    return jsonify(new_ticket(d["issue"], d["ward"], d.get("text", ""), d.get("lang", "en")))


@app.post("/api/tickets/<tid>/fix")
def fix(tid):
    t = get(tid)
    if not t:
        return jsonify(error="not found"), 404
    t["status"], t["evidence"] = "marked_fixed", bool((request.json or {}).get("evidence"))
    t["claims"] += 1
    log(t, "Marked fixed " + ("with photo proof" if t["evidence"] else "without proof"))
    return jsonify(t)


@app.post("/api/tickets/<tid>/verify")
def verify(tid):
    t = get(tid)
    if not t:
        return jsonify(error="not found"), 404
    if (request.json or {}).get("answer") == "yes":
        t["status"] = "verified"
        log(t, "Citizen confirmed the repair on the callback")
    else:
        t["status"], t["denied"] = "reopened", t["denied"] + 1
        log(t, "Citizen said it is not fixed: reopened")
    return jsonify(t)


@app.post("/api/webhook/vaani")
def webhook():
    """Optional: a phone-call result from a voice platform (for example Vaani) can close the loop."""
    d = request.json or {}
    return verify(d.get("ticket_id", ""))


seed()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
