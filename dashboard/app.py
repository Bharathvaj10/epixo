from datetime import datetime

from flask import Flask, redirect, render_template, url_for

app = Flask(__name__)

DEMO_DETECTIONS = [
    {"id": "101", "material": "PET"},
    {"id": "102", "material": "NON-PET"},
    {"id": "103", "material": "PET"},
]


@app.route("/")
def dashboard():
    pet_count = sum(item["material"] == "PET" for item in DEMO_DETECTIONS)

    return render_template(
        "index.html",
        total=len(DEMO_DETECTIONS),
        pet=pet_count,
        nonpet=len(DEMO_DETECTIONS) - pet_count,
        detections=DEMO_DETECTIONS[-10:],
        target_id="103",
        target_x="120",
        target_y="85",
        target_status="READY FOR PICKUP",
        timestamp=int(datetime.now().timestamp()),
    )


@app.route("/clear")
def clear_history():
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
