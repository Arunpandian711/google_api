from flask import Flask, request, send_file, jsonify
from gtts import gTTS
import uuid
import os

app = Flask(__name__)

@app.route("/tts/tamil", methods=["POST"])
def tamil_tts():
    try:
        data = request.get_json()
        text = data.get("text", "")

        if not text:
            return jsonify({"error": "No text provided"}), 400

        filename = f"tamil_{uuid.uuid4().hex}.mp3"

        # Convert text to Tamil voice
        tts = gTTS(text=text, lang='ta')
        tts.save(filename)

        return send_file(filename, mimetype="audio/mpeg")

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        # Clean up old files if needed
        pass


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
