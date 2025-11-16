from app import create_app

print("🔁 Starting Flask App...")  # ✅ kiểm tra log

app = create_app()

if __name__ == "__main__":
    print("🚀 App is running at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5001, debug=True, use_reloader=False)
