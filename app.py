from flask import Flask, request, redirect, render_template_string
from datetime import datetime

app = Flask(__name__)
posts = [{"title": "أهلاً بكم في عالمي الجديد ✨", "content": "أهلاً فيكم .. أنا عماد العبسي، وهذي مدونتي الجديدة.\n\nهنا بكتب لكم كل شي من قلبي .. أفكاري، يومياتي، قصصي، وكل شي يلهمني.\n\nنورتوا المكان، وأتمنى يعجبكم ❤️", "date": "28 نوفمبر 2026"}]

STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;700;800;900&display=swap');
*{font-family:'Tajawal',sans-serif;box-sizing:border-box;margin:0;padding:0}
body{background:#080812;color:#fff;direction:rtl;overflow-x:hidden}
a{text-decoration:none}
.topbar{position:fixed;top:0;left:0;right:0;z-index:99;background:rgba(0,0,0,.85);backdrop-filter:blur(15px);display:flex;justify-content:space-between;align-items:center;padding:13px 18px;border-bottom:1px solid #222}
.logo{font-weight:900;font-size:19px;letter-spacing:.5px}
.logo span{color:#facc15}
.logo small{display:block;font-size:10px;color:#aaa;letter-spacing:2px}
.nav-btn{background:#facc15;color:#000;padding:9px 16px;border-radius:999px;font-weight:900;font-size:14px}
.hero{margin-top:60px;background:linear-gradient(135deg,#4c1d95,#be185d,#f59e0b,#7c3aed);background-size:300% 300%;animation:move 8s infinite alternate;padding:55px 20px 70px;text-align:center;border-radius:0 0 40px 40px;position:relative}
@keyframes move{from{background-position:0% 0%}to{background-position:100% 100%}}
.avatar{width:110px
