from flask import Flask, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

@app.route("/api/new_submission",methods=["POST"])
def log_submission():
  data = request.get_json()
  print("New Submission")
  return {"message":"Logged"},200

if __name__ == "__main__":
  print("Server started")
  app.run(port=5000)