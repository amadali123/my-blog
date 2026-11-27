from flask import Flask, request, redirect, render_template_string

app = Flask(__name__)
posts = [{"title": "أهلاً بكم في مدونتي", "content": "هذا أول منشور في مدونتي الجديدة!"}]

HTML = """
<h1>مدونتي</h1>
<a href="/new">+ منشور جديد</a><hr>
{% for p in posts %}
<h2>{{ p.title }}</h2>
<p>{{ p.content }}</p><hr>
{% endfor %}
"""

NEW = """
<h1>منشور جديد</h1>
<form method="post">
<input name="title" placeholder="العنوان" required><br><br>
<textarea name="content" placeholder="اكتب هنا..." required></textarea><br><br>
<button>نشر</button>
</form>
"""

@app.route("/")
def home():
    return render_template_string(HTML, posts=posts)

@app.route("/new", methods=["GET","POST"])
def new():
    if request.method == "POST":
        posts.insert(0, {"title": request.form["title"], "content": request.form["content"]})
        return redirect("/")
    return render_template_string(NEW)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
