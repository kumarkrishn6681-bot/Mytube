with open("app.py", "r", encoding="utf-8") as f:
    code = f.read()

if "send_from_directory" not in code:
    code = code.replace(
        "from flask import Flask, request, redirect, session, render_template_string",
        "from flask import Flask, request, redirect, session, render_template_string, send_from_directory"
    )

old_line = 'return app.send_static_file("../uploads/"+name)'
new_line = 'return send_from_directory("uploads", name)'

if old_line in code:
    code = code.replace(old_line, new_line)
    with open("app.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("✅ Video route fix ho gaya!")
else:
    print("⚠️ Route pehle se updated hai ya alag likha hai.")
