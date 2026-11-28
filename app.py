# Amad World - عالمك كامل في مكان واحد
# الملك: Amad Ali
# يشتغل على Render - بايثون - مصلح 100/100
from flask import Flask, render_template_string, request, redirect, session, jsonify
import os, random
app = Flask(__name__)
app.secret_key = "amad-world-king-2026"
users = {"771442859": {"name": "Amad Ali", "pass": "king123", "points": 999999, "vip": True}}
banned = {}
posts = [{"user": "Amad Ali", "text": "اهلا بكم في Amad World 👑", "likes": 1250, "vip": True}]
reports = []
chat_msgs = [{"user": "Amad Ali", "text": "اهلا بكم في دردشة Amad World 👑"}]
HTML_LOGIN = """
<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Amad World - عالمك كامل في مكان واحد</title>
<style>*{margin:0;padding:0;box-sizing:border-box;font-family:system-ui}
body{background:#0a0a0f;color:#fff}
.gold{color:#FFD700}.btn-gold{background:linear-gradient(135deg,#FFD700,#B8860B);color:#000;border:none;padding:14px;border-radius:12px;font-weight:900;width:100%;cursor:pointer}
.card{background:#15151f;border:1px solid #2a2a3a;border-radius:16px;padding:14px;margin:10px}
input{width:100%;padding:13px;margin:7px 0;border-radius:12px;border:1px solid #333;background:#1c1c28;color:#fff}</style></head><body>
<div style="text-align:center;padding:30px 20px"><div style="font-size:70px">👑</div>
<h1 class="gold">Amad World</h1><p><b>Amad Ali</b></p>
<p style="color:#FFD700">عالمك كامل في مكان واحد</p></div>
<div class="card"><h3>تسجيل الدخول</h3>
<form method="POST" action="/login">
<input name="user" placeholder="الرقم - 771442859" required>
<input name="pass" type="password" placeholder="كلمة السر" required>
<button class="btn-gold">دخول 👑</button></form>
<p style="text-align:center;font-size:12px;color:#888;margin-top:10px">VIP - تواصل مع المطور او ادفع عبر بنك الكريمي</p>
</div></body></html>
"""
@app.route("/")
def home():
    if "user" in session: return redirect("/app")
    return render_template_string(HTML_LOGIN)
@app.route("/login", methods=["POST"])
def login():
    u = request.form.get("user"); p = request.form.get("pass")
    if u in banned:
        return "<h2 style='text-align:center;color:red'>⚠️ القوانين: تم تقييد حسابك من الرسائل لمدة 3 ايام بسبب السب والشتم</h2>"
    if u in users and users[u]["pass"] == p:
        session["user"] = u; return redirect("/app")
    return "خطأ في الدخول"
HTML_APP = """
<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Amad World</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:system-ui}
body{background:#0a0a0f;color:#fff;padding-bottom:80px}
.gold{color:#FFD700}
.card{background:#15151f;border:1px solid #2a2a3a;border-radius:16px;padding:14px;margin:10px}
.btn-gold{background:linear-gradient(135deg,#FFD700,#B8860B);color:#000;border:none;padding:12px;border-radius:12px;font-weight:900;width:100%;cursor:pointer}
.bottom{position:fixed;bottom:0;left:0;right:0;background:#11111c;display:flex;justify-content:space-around;padding:10px 0;border-top:1px solid #2a2a3a}
.bottom a{color:#fff;text-decoration:none;text-align:center;font-size:12px}
.bottom a.active{color:#FFD700}
input,textarea{width:100%;padding:12px;margin:6px 0;border-radius:12px;border:1px solid #333;background:#1c1c28;color:#fff}
.vip{background:#FFD700;color:#000;font-size:11px;padding:2px 6px;border-radius:20px;font-weight:900}
</style></head><body>
<div style="padding:12px;display:flex;justify-content:space-between"><b class="gold">👑 Amad World</b><div>🔔 3 | <a href="/logout" style="color:#fff;text-decoration:none">🚪</a></div></div>
<div class="card" style="border-color:#FFD700">🔥 <b>فائز اليوم:</b> أحمد - 1250 نقطة <span class="vip">VIP</span></div>
<div class="card">🎁 <b>هدية اليوم:</b> +20 نقطة <form method="POST" action="/gift"><button class="btn-gold">خذها</button></form><p>نقاطك: {{POINTS}}</p></div>
<div class="card"><h3>📝 انشر منشور</h3>
<form method="POST" action="/post"><textarea name="text" placeholder="وش في بالك يا ملك؟" required></textarea><button class="btn-gold">نشر 👑</button></form></div>
<div class="card"><h3>📰 آخر المنشورات</h3>{{POSTS}}</div>
<div class="card"><h3>🎬 ريلز</h3><p>🎥 فيديو 1 - رياضة | ❤️ 1.2K</p><p>🎥 فيديو 2 - ضحك | ❤️ 890</p><a href="/reels" style="color:#FFD700">شاهد الكل</a></div>
<div class="card"><h3>🎥 سينما</h3><p>🎬 فيلم 1 - أكشن</p><p>🎬 فيلم 2 - كوميدي</p><a href="/cinema" style="color:#FFD700">دخول السينما</a></div>
<div class="card"><h3>🎮 العاب</h3><p>🎯 لعبة النقاط - العب واربح</p><a href="/games" style="color:#FFD700">العب الآن</a></div>
<div class="card"><h3>🛒 سوق</h3><p>👕 منتج 1 - 10$</p><p>📱 منتج 2 - 50$</p><a href="/shop" style="color:#FFD700">دخول السوق</a></div>
<div class="card"><h3>💬 دردشة</h3><a href="/chat" style="color:#FFD700">دخول الدردشة العامة</a></div>
<div class="card" style="border-color:red"><h3>🚨 زر الطوارئ - للملك فقط</h3>
<form method="POST" action="/emergency"><button style="background:red;color:#fff;border:none;padding:12px;border-radius:12px;width:100%;font-weight:900">تفعيل الطوارئ - حظر الكل</button></form></div>
<div class="bottom">
<a href="/app" class="active">🏠<br>الرئيسية</a><a href="/reels">🎬<br>ريلز</a><a href="/cinema">🎥<br>سينما</a><a href="/games">🎮<br>العاب</a><a href="/shop">🛒<br>سوق</a><a href="/chat">💬<br>دردشة</a>
</div></body></html>
"""
@app.route("/app")
def app_page():
    if "user" not in session: return redirect("/")
    u = session["user"]
    posts_html = ""
    for p in reversed(posts):
        posts_html += f"<div style='border-bottom:1px solid #333;padding:10px 0'><b>{p['user']}</b> {'<span class=vip>VIP</span>' if p.get('vip') else ''}<p>{p['text']}</p>❤️ {p['likes']}</div>"
    html = HTML_APP.replace("{{POINTS}}", str(users[u]["points"])).replace("{{POSTS}}", posts_html or "لا يوجد منشورات بعد")
    return render_template_string(html)
@app.route("/post", methods=["POST"])
def post():
    if "user" not in session: return redirect("/")
    t = request.form.get("text","").strip()
    if t:
        bad = ["سب", "شتيمة", "قذف"]
        if any(w in t for w in bad):
            banned[session["user"]] = "3 ايام"
            return "<h2 style='text-align:center;color:red'>⚠️ القوانين: تم تقييد حسابك من الرسائل لمدة 3 ايام بسبب السب والشتم</h2><a href='/app'>رجوع</a>"
        posts.append({"user": users[session["user"]]["name"], "text": t, "likes": 0, "vip": users[session["user"]].get("vip", False)})
        users[session["user"]]["points"] += 10
    return redirect("/app")
@app.route("/gift", methods=["POST"])
def gift():
    if "user" in session: users[session["user"]]["points"] += 20
    return redirect("/app")
@app.route("/logout")
def logout():
    session.clear(); return redirect("/")
@app.route("/emergency", methods=["POST"])
def emergency():
    if "user" in session and session["user"] == "771442859":
        return "<h1 style='text-align:center;color:red'>🚨 تم تفعيل الطوارئ - تم حظر الكل بأمر الملك</h1><a href='/app'>رجوع</a>"
    return "للمالك فقط"
@app.route("/reels")
def reels():
    if "user" not in session: return redirect("/")
    return render_template_string("""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{background:#000;color:#fff;font-family:system-ui;text-align:center;padding-bottom:80px}.card{background:#15151f;margin:10px;border-radius:16px;padding:15px}a{color:#FFD700}</style></head><body>
    <h2 style="color:#FFD700;padding:15px">🎬 ريلز - Amad World</h2>
    <div class="card"><h3>⚽ ريلز رياضة</h3><p style="font-size:60px">🎥</p><p>أهداف اليوم 🔥</p><p>❤️ 1.2K | 💬 340 | 🔁 120</p><button style="background:#FFD700;border:none;padding:10px;border-radius:10px;width:100%;font-weight:900">❤️ إعجاب</button></div>
    <div class="card"><h3>😂 ريلز ضحك</h3><p style="font-size:60px">🎥</p><p>مقطع مضحك 😂</p><p>❤️ 890 | 💬 210</p><button style="background:#FFD700;border:none;padding:10px;border-radius:10px;width:100%;font-weight:900">❤️ إعجاب</button></div>
    <div class="card"><h3>🎮 ريلز العاب</h3><p style="font-size:60px">🎥</p><p>لقطة أسطورية 🎮</p><p>❤️ 2.1K</p><button style="background:#FFD700;border:none;padding:10px;border-radius:10px;width:100%;font-weight:900">❤️ إعجاب</button></div>
    <br><a href="/app">⬅ رجوع للرئيسية</a></body></html>
    """)
@app.route("/cinema")
def cinema():
    if "user" not in session: return redirect("/")
    return render_template_string("""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{background:#0a0a0f;color:#fff;font-family:system-ui;padding-bottom:80px}.card{background:#15151f;margin:10px;border-radius:16px;padding:15px}a{color:#FFD700}</style></head><body>
    <h2 style="color:#FFD700;padding:15px">🎥 سينما - Amad World</h2>
    <div class="card"><h3>🎬 فيلم أكشن</h3><p>⭐ 9.2 | 2 ساعة</p><button style="background:#FFD700;border:none;padding:10px;border-radius:10px;width:100%;font-weight:900">▶ مشاهدة</button></div>
    <div class="card"><h3>😂 فيلم كوميدي</h3><p>⭐ 8.5 | 1.5 ساعة</p><button style="background:#FFD700;border:none;padding:10px;border-radius:10px;width:100%;font-weight:900">▶ مشاهدة</button></div>
    <div class="card"><h3>👑 فيلم الملك - حصري VIP</h3><p>⭐ 10 | خاص بـ VIP فقط</p><button style="background:#FFD700;border:none;padding:10px;border-radius:10px;width:100%;font-weight:900">👑 مشاهدة VIP</button></div>
    <br><a href="/app">⬅ رجوع</a></body></html>
    """)
@app.route("/games")
def games():
    if "user" not in session: return redirect("/")
    u = session["user"]
    return render_template_string(f"""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{{background:#0a0a0f;color:#fff;font-family:system-ui;padding-bottom:80px}}.card{{background:#15151f;margin:10px;border-radius:16px;padding:15px}}a{{color:#FFD700}}button{{background:#FFD700;border:none;padding:12px;border-radius:12px;width:100%;font-weight:900;margin-top:8px}}</style></head><body>
    <h2 style="color:#FFD700;padding:15px">🎮 العاب - نقاطك: {users[u]['points']}</h2>
    <div class="card"><h3>🎯 لعبة النقاط</h3><p>اضغط واربح 10 نقاط</p><form method="POST" action="/play"><button>🎯 العب واربح +10</button></form></div>
    <div class="card"><h3>🎲 لعبة الحظ</h3><p>جرب حظك - ممكن تربح 50 أو تخسر 10</p><form method="POST" action="/luck"><button>🎲 جرب حظك</button></form></div>
    <div class="card"><h3>🏆 لوحة الشرف</h3><p>1. 👑 Amad Ali - 999999</p><p>2. أحمد - 1250</p><p>3. أنت - {users[u]['points']}</p></div>
    <br><a href="/app">⬅ رجوع</a></body></html>
    """)
@app.route("/play", methods=["POST"])
def play():
    if "user" in session: users[session["user"]]["points"] += 10
    return redirect("/games")
@app.route("/luck", methods=["POST"])
def luck():
    if "user" in session:
        r = random.choice([50, 50, -10, 20])
        users[session["user"]]["points"] += r
    return redirect("/games")
@app.route("/shop")
def shop():
    if "user" not in session: return redirect("/")
    return render_template_string("""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{background:#0a0a0f;color:#fff;font-family:system-ui;padding-bottom:80px}.card{background:#15151f;margin:10px;border-radius:16px;padding:15px}a{color:#FFD700}button{background:#FFD700;border:none;padding:10px;border-radius:10px;width:100%;font-weight:900}</style></head><body>
    <h2 style="color:#FFD700;padding:15px">🛒 سوق - Amad World</h2>
    <div class="card"><h3>👕 تيشيرت الملك 👑</h3><p>10$ - توصيل لكل اليمن</p><button>🛒 اطلب الآن - الكريمي</button></div>
    <div class="card"><h3>📱 جوال</h3><p>50$</p><button>🛒 اطلب الآن</button></div>
    <div class="card"><h3>👑 اشتراك VIP - 5$</h3><p>كل المميزات + أفلام حصرية + بدون إعلانات</p><button>👑 اشتري VIP - بنك الكريمي</button></div>
    <br><a href="/app">⬅ رجوع</a></body></html>
    """)
@app.route("/chat")
def chat():
    if "user" not in session: return redirect("/")
    msgs = "".join([f"<p><b>{m['user']}:</b> {m['text']}</p>" for m in chat_msgs])
    return render_template_string(f"""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{{background:#0a0a0f;color:#fff;font-family:system-ui;padding:15px}}input{{width:100%;padding:12px;border-radius:12px;background:#1c1c28;color:#fff;border:1px solid #333}}button{{background:#FFD700;border:none;padding:12px;border-radius:12px;width:100%;font-weight:900;margin-top:8px}}a{{color:#FFD700}}</style></head><body>
    <h2 style="color:#FFD700">💬 دردشة عامة</h2><div style="background:#15151f;padding:15px;border-radius:16px;margin:10px 0">{msgs}</div>
    <form method="POST" action="/send_chat"><input name="text" placeholder="اكتب رسالتك... احترم القوانين ⚠️" required><button>إرسال 💬</button></form>
    <br><a href="/app">⬅ رجوع</a></body></html>
    """)
@app.route("/send_chat", methods=["POST"])
def send_chat():
    if "user" not in session: return redirect("/")
    if session["user"] in banned:
        return "<h2 style='text-align:center;color:red'>⚠️ تم تقييدك 3 ايام بسبب السب والشتم</h2><a href='/app'>رجوع</a>"
    t = request.form.get("text","")
    if t: chat_msgs.append({"user": users[session["user"]]["name"], "text": t})
    return redirect("/chat")
@app.route("/notifications")
def notifications():
    if "user" not in session: return redirect("/")
    return render_template_string("""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{background:#0a0a0f;color:#fff;font-family:system-ui;padding:15px}.card{background:#15151f;margin:10px;border-radius:16px;padding:15px}a{color:#FFD700}</style></head><body>
    <h2 style="color:#FFD700">🔔 إشعاراتك</h2>
    <div class="card">❤️ أحمد أعجب بمنشورك</div>
    <div class="card">🎁 حصلت على +20 نقطة هدية اليوم</div>
    <div class="card">👑 الملك Amad Ali نشر منشور جديد</div>
    <div class="card">🏆 أنت في المركز 3 في لوحة الشرف</div>
    <br><a href="/app">⬅ رجوع</a></body></html>
    """)
@app.route("/report", methods=["POST"])
def report():
    target = request.form.get("target", "مستخدم")
    reason = request.form.get("reason", "مخالفة")
    reports.append({"target": target, "reason": reason, "from": session.get("user","؟")})
    return "<h2 style='text-align:center'>✅ تم إرسال البلاغ للملك - شكرا لك</h2><a href='/app'>رجوع</a>"
@app.route("/king")
def king_panel():
    if session.get("user") != "771442859":
        return "<h2 style='text-align:center;color:red'>⛔ هذي الصفحة للملك فقط 👑</h2><a href='/app'>رجوع</a>"
    users_html = "".join([f"<p>👤 {u} - {d['name']} - نقاط: {d['points']} - VIP: {d.get('vip')} - <a href='/unban/{u}'>فك الحظر</a> | <a href='/ban/{u}'>حظر 3 ايام</a></p>" for u,d in users.items()])
    reports_html = "".join([f"<p>⚠️ بلاغ على {r['target']} - السبب: {r['reason']} - من: {r['from']}</p>" for r in reports]) or "لا يوجد بلاغات"
    return render_template_string(f"""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{{background:#0a0a0f;color:#fff;font-family:system-ui;padding:15px}}a{{color:#FFD700}}.card{{background:#15151f;margin:10px;border-radius:16px;padding:15px}}</style></head><body>
    <h1 style="color:#FFD700;text-align:center">👑 لوحة تحكم الملك - Amad Ali</h1>
    <div class="card"><h3>👥 المستخدمين - {len(users)} مستخدم</h3>{users_html}</div>
    <div class="card"><h3>⚠️ البلاغات</h3>{reports_html}</div>
    <div class="card"><h3>📊 إحصائيات</h3><p>📝 المنشورات: {len(posts)}</p><p>💬 رسائل الدردشة: {len(chat_msgs)}</p><p>🚫 المحظورين: {len(banned)}</p></div>
    <div class="card"><h3>🚨 طوارئ</h3><form method="POST" action="/emergency"><button style="background:red;color:#fff;border:none;padding:12px;border-radius:12px;width:100%;font-weight:900">تفعيل الطوارئ - حظر الكل</button></form></div>
    <br><a href="/app">⬅ رجوع للرئيسية</a></body></html>
    """)
@app.route("/ban/<uid>")
def ban_user(uid):
    if session.get("user") != "771442859": return "للمالك فقط"
    banned[uid] = "3 ايام"
    return redirect("/king")
@app.route("/unban/<uid>")
def unban_user(uid):
    if session.get("user") != "771442859": return "للمالك فقط"
    if uid in banned: del banned[uid]
    return redirect("/king")
@app.route("/api/stats")
def api_stats():
    return jsonify({"users": len(users), "posts": len(posts), "king": "Amad Ali", "site": "Amad World - عالمك كامل في مكان واحد"})
@app.route("/profile")
def profile():
    if "user" not in session: return redirect("/")
    u = session["user"]; d = users[u]
    return render_template_string(f"""
    <html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>body{{background:#0a0a0f;color:#fff;font-family:system-ui;padding:15px;text-align:center}}a{{color:#FFD700}}.card{{background:#15151f;margin:10px;border-radius:16px;padding:15px}}button{{background:linear-gradient(135deg,#FFD700,#B8860B);border:none;padding:12px;border-radius:12px;width:100%;font-weight:900;margin-top:8px}}</style></head><body>
    <div style="font-size:70px">👑</div>
    <h1 style="color:#FFD700">{d['name']}</h1>
    <p>@{u} {'<span style="background:#FFD700;color:#000;padding:2px 8px;border-radius:20px;font-size:12px;font-weight:900">VIP 👑</span>' if d.get('vip') else '<span>عادي</span>'}</p>
    <p style="margin-top:10px">عالمك كامل في مكان واحد</p>
    <div class="card"><h3>💰 نقاطك: {d['points']}</h3><p>📝 منشوراتك: {len([p for p in posts if p['user']==d['name']])}</p></div>
    <div class="card"><h3>👑 ترقية VIP - 5 دولار</h3><p>أفلام حصرية + بدون إعلانات + شارة ذهبية</p><p>ادفع عبر بنك الكريمي - ثم تواصل مع الملك</p><form method="POST" action="/request_vip"><button>👑 اطلب VIP الآن</button></form></div>
    <div class="card"><h3>⚙️ إعدادات</h3><p>🔔 الإشعارات: مفعلة</p><p>🌙 الوضع: ليلي</p><p>🔒 الخصوصية: أصدقاء فقط</p></div>
    <br><a href="/app">⬅ رجوع للرئيسية</a> | <a href="/king">لوحة الملك</a> | <a href="/logout">🚪 خروج</a></body></html>
    """)
@app.route("/request_vip", methods=["POST"])
def request_vip():
    if "user" in session:
        reports.append({"target": session["user"], "reason": "طلب VIP - 5 دولار - بنك الكريمي", "from": session["user"]})
    return "<h2 style='text-align:center;color:#FFD700'>✅ تم إرسال طلب VIP للملك 👑<br>تواصل مع الملك على 771442859</h2><a href='/app'>رجوع</a>"
@app.route("/make_vip/<uid>")
def make_vip(uid):
    if session.get("user") != "771442859": return "للمالك فقط"
    if uid in users: users[uid]["vip"] = True
    return redirect("/king")
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
# ===== نهاية Amad World =====
# الملك: Amad Ali - 771442859
