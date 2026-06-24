#fcgjhtdghn thids is the new final model 
from flask import Flask, render_template, redirect
from datetime import datetime

app = Flask(__name__)

BOTTLE_FILE = "/home/alpha5/Desktop/bt_detection/bottle_types.txt"
COORD_FILE = "/home/alpha5/Desktop/bt_detection/robot_coordinates.txt"


@app.route("/")
def dashboard():

    pet_count = 0
    nonpet_count = 0
    detections = []

    try:
        with open(BOTTLE_FILE, "r") as f:

            lines = f.readlines()

            for line in lines:

                line = line.strip()

                if not line:
                    continue

                parts = line.split(",")

                bottle_id = parts[0].replace("ID:", "")
                material = parts[1]

                detections.append({
                    "id": bottle_id,
                    "material": material
                })

                if material == "PET":
                    pet_count += 1
                else:
                    nonpet_count += 1

    except Exception as e:
        print(e)

    total = pet_count + nonpet_count

    # Pickup Target Data
    target_id = "-"
    target_x = "-"
    target_y = "-"
    target_status = "NO OBJECT"

    try:
        with open(COORD_FILE, "r") as f:

            line = f.readline().strip()

            if line.startswith("ID:"):

                parts = line.split(",")

                target_id = parts[0].split(":")[1]
                target_x = parts[1].split(":")[1]
                target_y = parts[2].split(":")[1]

                target_status = "READY FOR PICKUP"

    except Exception as e:
        print(e)

    return render_template(
        "index.html",
        total=total,
        pet=pet_count,
        nonpet=nonpet_count,
        detections=detections[-10:],
        target_id=target_id,
        target_x=target_x,
        target_y=target_y,
        target_status=target_status,
        timestamp=int(datetime.now().timestamp())
    )


@app.route("/clear")
def clear_history():

    try:
        open(BOTTLE_FILE, "w").close()

        with open(COORD_FILE, "w") as f:
            f.write("NO_OBJECT_IN_PICKUP_ZONE")

    except Exception as e:
        print(e)

    return redirect("/")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)