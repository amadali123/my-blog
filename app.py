# Amad World V25 - V18 الكامل + V20 + V21 + V24 - المدموج النهائي - الملك 👑 - بدون اخطاء
import os, time, hashlib, sqlite3, urllib.parse, requests, difflib, random, string, re
from flask import Flask, request, jsonify, session, render_template_string
app = Flask(__name__)
app.secret_key = "amad-world-king-2026"
app.config["MAX_CONTENT_LENGTH"] = 50*1024*1024
DB = "amad.db"
ADMIN_CODE = os.environ.get("ADMIN_CODE", "CHANGE_ME_IN_RENDER")
SETTINGS = {"maintenance": False, "last_error": "لا يوجد خلل - كل شي تمام ✅", "admin_approved": False, "admin_pending": ""}
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
    c=db()
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT, is_king INTEGER DEFAULT 0, bio TEXT DEFAULT '', avatar TEXT DEFAULT '👑', created_at INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, type TEXT, title TEXT, content TEXT, url TEXT, created_at INTEGER, views INTEGER DEFAULT 0, likes_count INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS saved(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, item_title TEXT, item_type TEXT, item_url TEXT, created_at INTEGER, UNIQUE(user_id, item_title))")
    c.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id INTEGER, receiver_id INTEGER, text TEXT, created_at INTEGER, reply_to_text TEXT DEFAULT '', media_url TEXT DEFAULT '', media_type TEXT DEFAULT '', media_name TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS message_reactions(id INTEGER PRIMARY KEY AUTOINCREMENT, message_id INTEGER, user_id INTEGER, emoji TEXT, UNIQUE(message_id, user_id))")
    c.execute("CREATE TABLE IF NOT EXISTS stories(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, text TEXT, created_at INTEGER, media_url TEXT DEFAULT '', media_type TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS blocks(id INTEGER PRIMARY KEY AUTOINCREMENT, blocker_id INTEGER, blocked_id INTEGER, UNIQUE(blocker_id, blocked_id))")
    c.execute("CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY AUTOINCREMENT, reporter_id INTEGER, reported_id INTEGER, reason TEXT, created_at INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS follows(id INTEGER PRIMARY KEY AUTOINCREMENT, follower_id INTEGER, following_id INTEGER, created_at INTEGER, UNIQUE(follower_id, following_id))")
    c.execute("CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY AUTOINCREMENT, caller_id INTEGER, receiver_id INTEGER, type TEXT, created_at INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, action TEXT, created_at INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS banned_users(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER UNIQUE, username TEXT, reason TEXT, until INTEGER, permanent INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS likes(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, post_id INTEGER, created_at INTEGER, UNIQUE(user_id, post_id))")
    c.execute("CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, post_id INTEGER, text TEXT, created_at INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS points(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER UNIQUE, points INTEGER DEFAULT 0, views INTEGER DEFAULT 0, last_daily TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS user_badges(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER UNIQUE, is_vip INTEGER DEFAULT 0, is_verified INTEGER DEFAULT 0, warn_count INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, text TEXT, created_at INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS saves(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, title TEXT, type TEXT, url TEXT, created_at INTEGER)")
    for col in ["reply_to_text","media_url","media_type","media_name"]:
        try: c.execute(f"ALTER TABLE messages ADD COLUMN {col} TEXT DEFAULT ''")
        except: pass
    for col in ["views","likes_count"]:
        try: c.execute(f"ALTER TABLE posts ADD COLUMN {col} INTEGER DEFAULT 0")
        except: pass
    for col in ["media_url","media_type"]:
        try: c.execute(f"ALTER TABLE stories ADD COLUMN {col} TEXT DEFAULT ''")
        except: pass
    k=c.execute("SELECT * FROM users WHERE username='amad'").fetchone()
    if not k:
        pw=hashlib.sha256("king123".encode()).hexdigest()
        c.execute("INSERT INTO users(username,password,is_king,bio,avatar,created_at) VALUES(?,?,?,?,?,?)",("amad",pw,1,"الملك 👑 - صاحب Amad World","👑",int(time.time())))
    c.commit(); c.close()
init()
def log_activity(username, action):
    try:
        c=db(); c.execute("INSERT INTO activity(username,action,created_at) VALUES(?,?,?)",(username,action,int(time.time()))); c.commit(); c.close()
    except: pass
def check_ban(uid):
    c=db(); b=c.execute("SELECT * FROM banned_users WHERE user_id=?",(uid,)).fetchone()
    if not b: c.close(); return None
    if b["permanent"]==1: c.close(); return b
    if b["until"] and int(time.time()) > b["until"]:
        c.execute("DELETE FROM banned_users WHERE user_id=?",(uid,)); c.commit(); c.close(); return None
    c.close(); return b
def add_points(uid, amount, reason=""):
    try:
        c=db(); c.execute("INSERT OR IGNORE INTO points(user_id, points, views) VALUES(?,?,?)",(uid,0,0)); c.execute("UPDATE points SET points = points + ? WHERE user_id=?",(amount,uid)); c.commit(); c.close()
    except: pass
def get_user_points(uid):
    c=db(); r=c.execute("SELECT * FROM points WHERE user_id=?",(uid,)).fetchone(); c.close(); return r["points"] if r else 0
def get_user_views(uid):
    c=db(); r=c.execute("SELECT COALESCE(SUM(views),0) as total FROM posts WHERE user_id=?",(uid,)).fetchone(); c.close(); return r["total"] or 0
def is_admin_approved(): return SETTINGS.get("admin_approved", False)
def cleanup_v18():
    try:
        c=db(); now=int(time.time())
        rows=c.execute("SELECT id, media_url, media_type FROM messages WHERE created_at<? AND media_url!=''",(now-3*86400,)).fetchall()
        for r in rows:
            if r["media_type"]=="image" and len(r["media_url"] or "")>200000:
                c.execute("UPDATE messages SET media_url='', media_type='deleted', text='📷 الصورة انحذفت بعد 3 ايام عشان ما تثقل قاعدة البيانات' WHERE id=?",(r["id"],))
        rows2=c.execute("SELECT id FROM messages WHERE created_at<? AND media_type='video'",(now-1*86400,)).fetchall()
        for r in rows2: c.execute("UPDATE messages SET media_url='', media_type='deleted', text='🎥 الفيديو انحذف بعد يوم واحد عشان ما يثقل قاعدة البيانات' WHERE id=?",(r["id"],))
        c.execute("DELETE FROM stories WHERE created_at<?",(now-86400,))
        rows3=c.execute("SELECT id FROM posts WHERE type='short' AND created_at<? AND url LIKE 'data:%'",(now-86400,)).fetchall()
        for r in rows3: c.execute("UPDATE posts SET url='' WHERE id=?",(r["id"],))
        c.commit(); c.close()
    except: pass
def fix_search(q):
    q=(q or "").strip().lower()
    words={"افلام":"افلام","فلم":"افلام","فيلم":"افلام","movies":"افلام","مسلسلات":"مسلسلات","مسلسل":"مسلسلات","series":"مسلسلات","انمي":"انميات","انميات":"انميات","anime":"انميات","العاب":"العاب","لعبة":"العاب","games":"العاب","سيارات":"سيارات","كرة":"كرة قدم","قدم":"كرة قدم","حرب":"حرب","ذكاء":"ذكاء","بنات":"بنات","اكشن":"اكشن","ببجي":"PUBG Mobile","بوبجي":"PUBG Mobile","فري فاير":"Free Fire","فيفا":"FIFA Mobile","رعب":"رعب","كوميدي":"كوميدي","حب":"حب"}
    if q in words: return words[q]
    m=difflib.get_close_matches(q, list(words.keys()), n=1, cutoff=0.6)
    if m: return words[m[0]]
    return q
GAME_SITES=[{"name":"Steam - Free","url":"https://store.steampowered.com/search/?category2=3&specials=1&ndl=1"},{"name":"itch.io - Free","url":"https://itch.io/games/free"},{"name":"CrazyGames","url":"https://www.crazygames.com/"},{"name":"【entity-Poki¦canonical_name=Poki】","url":"https://poki.com/"},{"name":"Kongregate","url":"https://www.kongregate.com/"},{"name":"Miniclip","url":"https://www.miniclip.com/games/"},{"name":"Armor Games","url":"https://armorgames.com/"},{"name":"Newgrounds","url":"https://www.newgrounds.com/games/"}]
MOVIE_SITES=[{"name":"Archive.org - مجاني + تحميل","url":"https://archive.org/details/movies","can_download":True},{"name":"【entity-Tubi¦canonical_name=Tubi】 - مجاني","url":"https://tubitv.com/","can_download":False},{"name":"【entity-Pluto TV¦canonical_name=Pluto TV】 - مجاني","url":"https://pluto.tv/","can_download":False},{"name":"Plex - مجاني","url":"https://watch.plex.tv/","can_download":False},{"name":"YouTube - Public Domain","url":"https://www.youtube.com/","can_download":False},{"name":"Internet Archive - Anime","url":"https://archive.org/details/animation","can_download":True}]
def get_all_games(cat):
    out=[]
    try:
        r=requests.get(f"https://www.freetogame.com/api/games?category={urllib.parse.quote(cat)}", timeout=5)
        data=r.json() if isinstance(r.json(), list) else []
        for g in data[:30]: out.append({"title":g.get("title","لعبة"),"desc":f"{g.get('short_description','لعبة مجانية')[:80]} - مجانية 100%","rating":"9.0","download":g.get("game_url","https://www.freetogame.com"),"play_url":g.get("game_url",""),"thumbnail":g.get("thumbnail",""),"server":"FreeToGame - Steam / مجاني قانوني","can_download":True,"genre":g.get("genre",""),"platform":g.get("platform","PC")})
        if out: return out
    except: pass
    try:
        cat_map={"سيارات":"racing","كرة قدم":"soccer","حرب":"shooter","ذكاء":"puzzle","بنات":"cooking","اكشن":"action"}
        r=requests.get(f"https://api.rawg.io/api/games?key=8f6e1b3a2d1a4f3b8a1c2d3e4f5a6b7c&genres={cat_map.get(cat,'action')}&page_size=50", timeout=4)
        for g in r.json().get("results",[])[:50]:
            name=g.get("name","لعبة"); q=urllib.parse.quote(name); out.append({"title":name,"desc":f"لعبة {name} - مجانية","rating":str(round(float(g.get("rating",4.5))*2,1)),"download":f"https://apkpure.com/search?q={q}","play_url":f"https://store.steampowered.com/search/?term={q}","server":"سيرفر RAWG","can_download":True})
        if out: return out
    except Exception as e: SETTINGS["last_error"]=f"سيرفر RAWG فيه خلل: {str(e)[:80]}"
    fallback={"سيارات":["Car Parking Multiplayer","Real Racing 3","Asphalt 9","Traffic Racer","Extreme Car Driving","Drift Max Pro","Bus Simulator","Truck Simulator","CarX Drift Racing","Hill Climb Racing","Need for Speed","Forza Horizon","BeamNG Drive","GTA San Andreas","MadOut 2","Traffic Rider","City Car Driving","Parking Master","Drift Hunters","Offroad Outlaws"],"كرة قدم":["eFootball 2026","Dream League Soccer","FIFA Mobile","Score Hero","Soccer Super Star","Penalty Shooters","Football Strike","Top Eleven","Soccer Stars","Mini Football","Real Football","World Soccer League","Flick Soccer","Head Ball 2","Soccer Manager","PES 2026","FIFA 2026","Football Manager","Soccer Cup","Super Soccer"],"حرب":["PUBG Mobile","Free Fire","Call of Duty Mobile","Sniper 3D","World War Heroes","Critical Ops","Fortnite","Apex Legends Mobile","Warzone Mobile","Battlefield Mobile","Modern Strike","Standoff 2","Counter Strike","Valorant Mobile","World of Tanks","Guns of Boom","Shadowgun","Dead Trigger","Zombie Shooter","Commando"],"ذكاء":["Brain Test","Chess","Sudoku","Candy Crush","Brain Out","Math Master","Wordle","2048","Ludo King","Rummy","Quiz Up","Brain Dots","Flow Free","Block Puzzle","Mahjong","Crossword","Memory Game","Puzzle Quest","Brain Age","Logic Games"],"بنات":["Cooking Fever","Dress Up","Makeup Games","Barbie Dreamhouse","My Talking Tom","Cooking Diary","Fashion Battle","Princess Salon","Candy Makeup","Hair Salon","Nail Salon","Baby Care","Pet Rescue","My Talking Angela","Doll House","Cooking Mama","Fashion Star","Makeup Salon","Princess Dress","Baking Games"],"اكشن":["Subway Surfers","Temple Run","Shadow Fight","Stickman Legends","Ninja Arashi","Run Race","Zombie Catchers","Plants vs Zombies","Clash of Clans","Brawl Stars","Clash Royale","Among Us","Stumble Guys","Fall Guys","Minecraft","GTA Vice City","Max Payne","Ninja Jump","Samurai Jack","Kung Fu Panda"]}
    games=fallback.get(cat, fallback["اكشن"])
    for g in games:
        q=urllib.parse.quote(g); out.append({"title":g,"desc":f"لعبة {g} - مجانية - تلعبها من داخل Amad World","rating":"8.8","download":f"https://apkpure.com/search?q={q}","play_url":f"https://www.crazygames.com/search?q={q}","server":"سيرفر APKPure / CrazyGames","can_download":True})
    return out
def get_real_movies(query_or_year):
    results=[]
    try:
        url=f"https://archive.org/advancedsearch.php?q=mediatype:movies+AND+title:({urllib.parse.quote(str(query_or_year))})&fl[]=identifier,title,description,downloads&rows=30&output=json"
        r=requests.get(url, timeout=5)
        for doc in r.json().get("response",{}).get("docs",[]):
            ident=doc.get("identifier","")
            if ident: results.append({"title":str(doc.get("title","فيلم"))[:60],"desc":str(doc.get("description","فيلم مجاني من Archive.org - حقيقي 100%")[:90]),"rating":"8.0","url":f"https://archive.org/embed/{ident}","download_url":f"https://archive.org/download/{ident}","can_download":True,"server":"Archive.org - مجاني حقيقي - تقدر تشوفه","real":True,"type":"فيلم"})
    except Exception as e: SETTINGS["last_error"]=f"Archive.org فيه خلل: {str(e)[:80]}"
    try:
        r=requests.get(f"https://yts.mx/api/v2/list_movies.json?query_term={urllib.parse.quote(str(query_or_year))}&limit=30", timeout=5)
        for m in (r.json().get("data",{}).get("movies",[]) or []): results.append({"title":m.get("title","فيلم"),"desc":f"فيلم {m.get('year','')} - موجود في YTS - للتحميل","rating":str(m.get("rating",7.0)),"url":m.get("url","https://yts.mx"),"download_url":m.get("url","https://yts.mx"),"can_download":True,"server":"YTS - للتحميل","real":True,"type":"فيلم"})
    except Exception as e: SETTINGS["last_error"]=f"YTS فيه خلل: {str(e)[:80]}"
    if not results:
        try:
            r=requests.get(f"https://api.themoviedb.org/3/search/movie?api_key=04c35731a5ee918f014970082a0088b1&query={urllib.parse.quote(str(query_or_year))}", timeout=5)
            for m in r.json().get("results",[])[:20]: results.append({"title":m.get("title","فيلم"),"desc":f"معلومات فقط - {str(m.get('overview',''))[:70]}","rating":str(round(m.get("vote_average",7.0),1)),"url":f"https://tubitv.com/search/{urllib.parse.quote(m.get('title',''))}","download_url":"","can_download":False,"server":"TMDB - معلومات فقط / 【entity-Tubi¦canonical_name=Tubi】 - مجاني","real":False,"type":"فيلم"})
        except: pass
    try:
        url2=f"https://archive.org/advancedsearch.php?q=mediatype:movies+AND+(title:({urllib.parse.quote(str(query_or_year))})+OR+collection:(anime))&fl[]=identifier,title,description&rows=10&output=json"
        r2=requests.get(url2, timeout=4)
        for doc in r2.json().get("response",{}).get("docs",[])[:5]:
            ident=doc.get("identifier","")
            if ident: results.append({"title":str(doc.get("title","مسلسل"))[:60],"desc":"مسلسل / أنمي مجاني من Archive.org","rating":"8.5","url":f"https://archive.org/embed/{ident}","download_url":f"https://archive.org/download/{ident}","can_download":True,"server":"Archive.org - مسلسلات / أنميات - مجاني + تحميل","real":True,"type":"مسلسل / أنمي"})
    except: pass
    return results
def global_search(q):
    fixed=fix_search(q); results=[]
    for m in get_real_movies(q):
        if q.lower() in m["title"].lower() or difflib.SequenceMatcher(None, q.lower(), m["title"].lower()).ratio()>0.4: results.append({"type":"فيلم","title":m["title"],"desc":m["desc"],"url":m["url"],"download_url":m.get("download_url",""),"can_download":m.get("can_download",False)})
    for cat in ["سيارات","كرة قدم","حرب","ذكاء","بنات","اكشن"]:
        for g in get_all_games(cat):
            if fixed.lower() in g["title"].lower() or q.lower() in g["title"].lower(): results.append({"type":"لعبة","title":g["title"],"desc":g["desc"],"url":g.get("play_url",""),"download_url":g.get("download",""),"can_download":True})
    return results
YOUTUBE_SERVERS = ["https://piped.video/api/trending?region=US","https://pipedapi.kavin.rocks/trending?region=US","https://piped.video/api/trending?region=YE","https://pipedapi-libre.kavin.rocks/trending?region=US","https://piped.video/api/trending?region=SA","https://piped.video/api/trending?region=EG"]
@app.route("/api/shorts-infinite")
def shorts_infinite():
    page=int(request.args.get("page",1)); per_page=20; all_shorts=[]
    try:
        c=db(); rows=c.execute("SELECT posts.*, users.username, users.avatar FROM posts JOIN users ON users.id=posts.user_id WHERE posts.type='short' ORDER BY posts.created_at DESC LIMIT 100").fetchall(); c.close()
        for r in rows:
            d=dict(r); url=d.get("url") or d.get("content") or ""; title=d.get("title") or "شورت"
            if "youtube.com" in url or "youtu.be" in url:
                m=re.search(r"(?:v=|shorts/|youtu\.be/)([a-zA-Z0-9_-]{11})", url)
                if m: all_shorts.append({"id":f"local-{d['id']}","title":title,"username":d["username"],"avatar":d["avatar"],"video_url":f"https://www.youtube.com/embed/{m.group(1)}","is_youtube":True,"views":d.get("views",0),"likes":d.get("likes_count",0),"post_id":d["id"]})
            elif url.startswith("data:"): all_shorts.append({"id":f"local-{d['id']}","title":title,"username":d["username"],"avatar":d["avatar"],"video_url":url,"is_youtube":False,"views":d.get("views",0),"likes":d.get("likes_count",0),"post_id":d["id"]})
    except: pass
    for server_url in YOUTUBE_SERVERS:
        try:
            r=requests.get(server_url, timeout=4); data=r.json() if isinstance(r.json(), list) else []
            for v in data:
                vid=v.get("url","").replace("/watch?v=","")
                if vid and len(vid)==11: all_shorts.append({"id":f"yt-{vid}","title":v.get("title","شورت")[:70],"username":v.get("uploaderName","YouTube"),"avatar":"🎬","video_url":f"https://www.youtube.com/embed/{vid}","is_youtube":True,"views":v.get("views",0),"likes":0,"post_id":0})
            if len(all_shorts)>100: break
        except: continue
    try:
        offset=(page-1)*20; r=requests.get(f"https://archive.org/advancedsearch.php?q=mediatype:movies+AND+downloads:[100+TO+100000]&fl[]=identifier,title,description&rows=20&output=json&start={offset}", timeout=4)
        for doc in r.json().get("response",{}).get("docs",[]):
            ident=doc.get("identifier","")
            if ident: all_shorts.append({"id":f"arc-{ident}","title":str(doc.get("title","فيديو"))[:70],"username":"Archive.org","avatar":"📚","video_url":f"https://archive.org/embed/{ident}","is_youtube":False,"views":0,"likes":0,"post_id":0})
    except: pass
    free_videos=["https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/ForBiggerEscapes.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/ForBiggerJoyrides.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/ForBiggerMeltdowns.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/Sintel.mp4","https://storage.googleapis.com/gtv-videos-bucket/sample/TearsOfSteel.mp4"]
    for i,fv in enumerate(free_videos): all_shorts.append({"id":f"free-{page}-{i}","title":f"فيديو مجاني - Amad World - {page}-{i}","username":"Amad World","avatar":"👑","video_url":fv,"is_youtube":False,"views":0,"likes":0,"post_id":0})
    random.shuffle(all_shorts); start=(page-1)*per_page; end=start+per_page; page_shorts=all_shorts[start:end]
    if not page_shorts: random.shuffle(all_shorts); page_shorts=all_shorts[:per_page]
    return jsonify({"page":page,"shorts":page_shorts,"has_more":True,"total":len(all_shorts)})
@app.route("/api/shorts-million")
def shorts_million():
    try:
        r=requests.get("https://piped.video/api/trending?region=YE", timeout=5); data=r.json() if isinstance(r.json(), list) else []; out=[]
        for v in data[:30]:
            vid=v.get("url","").replace("/watch?v=","")
            if vid: out.append({"id":vid,"title":v.get("title","شورت")[:60]})
        if out: return jsonify(out)
    except: pass
    return jsonify([{"id":"9bZkp7q19f0","title":"شورت"},{"id":"dQw4w9WgXcQ","title":"شورت"},{"id":"kJQP7kiw5Fk","title":"شورت"},{"id":"JGwWNGJdvx8","title":"شورت"},{"id":"eKFTSSKCzWA","title":"شورت"}])
@app.route("/api/shorts")
def api_shorts(): return jsonify([{"id":"9bZkp7q19f0","title":"شورت"},{"id":"dQw4w9WgXcQ","title":"شورت"}])
@app.route("/api/notes", methods=["GET"])
def get_notes():
    cutoff=int(time.time())-86400; c=db(); c.execute("DELETE FROM notes WHERE created_at<?",(cutoff,)); rows=c.execute("SELECT notes.*, users.username, users.avatar FROM notes JOIN users ON users.id=notes.user_id WHERE notes.created_at>? ORDER BY notes.created_at DESC",(cutoff,)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/notes", methods=["POST"])
def add_note():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; text=(d.get("text","") or "").strip()[:60]
    if not text: return jsonify({"error":"اكتب ملاحظة"}),400
    c=db(); c.execute("DELETE FROM notes WHERE user_id=?",(session["uid"],)); c.execute("INSERT INTO notes(user_id,text,created_at) VALUES(?,?,?)",(session["uid"],text,int(time.time()))); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/notes/<int:note_id>/like", methods=["POST"])
def like_note(note_id):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    c=db(); note=c.execute("SELECT * FROM notes WHERE id=?",(note_id,)).fetchone()
    if note: c.execute("INSERT INTO messages(sender_id,receiver_id,text,created_at) VALUES(?,?,?,?)",(session["uid"],note["user_id"],"❤️ تفاعل مع ملاحظتك",int(time.time()))); c.commit()
    c.close(); return jsonify({"ok":True})
@app.route("/api/chat-list")
def chat_list_instagram():
    if "uid" not in session: return jsonify([])
    me=session["uid"]; c=db(); rows=c.execute("""SELECT users.id, users.username, users.avatar, users.is_king,
        (SELECT text FROM messages WHERE (sender_id=? AND receiver_id=users.id) OR (sender_id=users.id AND receiver_id=?) ORDER BY created_at DESC LIMIT 1) as last_msg,
        (SELECT created_at FROM messages WHERE (sender_id=? AND receiver_id=users.id) OR (sender_id=users.id AND receiver_id=?) ORDER BY created_at DESC LIMIT 1) as last_time,
        (SELECT COUNT(*) FROM messages WHERE sender_id=users.id AND receiver_id=?) as unread_count
        FROM users WHERE users.id != ? ORDER BY last_time DESC""",(me,me,me,me,me,me)).fetchall(); c.close()
    out=[]
    for r in rows:
        d=dict(r)
        if d["last_time"]:
            diff=int(time.time())-d["last_time"]
            if diff<60: d["time_text"]="الآن"
            elif diff<3600: d["time_text"]=f"{diff//60}د"
            elif diff<86400: d["time_text"]=f"{diff//3600}س"
            else: d["time_text"]=f"{diff//86400}ي"
        else: d["time_text"]=""; d["last_msg"]="ابدأ محادثة..."
        out.append(d)
    return jsonify(out)
@app.route("/api/reels/<int:post_id>/comment", methods=["POST"])
def reels_comment(post_id):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO comments(user_id, post_id, text, created_at) VALUES(?,?,?,?)",(session["uid"],post_id,d.get("text",""),int(time.time()))); c.commit(); c.close(); add_points(session["uid"],10); return jsonify({"ok":True})
@app.route("/api/reels/<int:post_id>/comments")
def reels_get_comments(post_id):
    c=db(); rows=c.execute("SELECT comments.*, users.username, users.avatar FROM comments JOIN users ON users.id=comments.user_id WHERE comments.post_id=? ORDER BY comments.created_at DESC LIMIT 20",(post_id,)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/game-sites")
def game_sites(): return jsonify(GAME_SITES)
@app.route("/api/movie-sites")
def movie_sites(): return jsonify(MOVIE_SITES)
@app.route("/api/maintenance")
def maint_api(): return jsonify({"maintenance":SETTINGS["maintenance"]})
@app.route("/api/profile/bio", methods=["POST"])
def save_bio():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("UPDATE users SET bio=? WHERE id=?",(d.get("bio",""),session["uid"])); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/profile/avatar", methods=["POST"])
def save_avatar():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("UPDATE users SET avatar=? WHERE id=?",(d.get("avatar","👑"),session["uid"])); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/profile/avatar-upload", methods=["POST"])
def avatar_upload():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; avatar_url=d.get("avatar_url","")
    if not avatar_url: return jsonify({"error":"اختر صورة"}),400
    if len(avatar_url)>1000000: return jsonify({"error":"الصورة كبيرة - اختر صورة اصغر"}),400
    c=db(); c.execute("UPDATE users SET avatar=? WHERE id=?",(avatar_url,session["uid"])); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/follow/<int:fid>", methods=["POST"])
def follow_v18(fid):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    me=session["uid"]
    if me==fid: return jsonify({"error":"ما تقدر تتابع نفسك"}),400
    c=db()
    try: c.execute("INSERT INTO follows(follower_id,following_id,created_at) VALUES(?,?,?)",(me,fid,int(time.time()))); c.commit(); return jsonify({"ok":True,"followed":True})
    except: c.execute("DELETE FROM follows WHERE follower_id=? AND following_id=?",(me,fid)); c.commit(); return jsonify({"ok":True,"followed":False})
    finally: c.close()
@app.route("/api/followers/<int:uid>")
def followers_count(uid):
    c=db(); n=c.execute("SELECT COUNT(*) as n FROM follows WHERE following_id=?",(uid,)).fetchone()["n"]; f=c.execute("SELECT COUNT(*) as n FROM follows WHERE follower_id=?",(uid,)).fetchone()["n"]; is_f=False
    if "uid" in session:
        r=c.execute("SELECT * FROM follows WHERE follower_id=? AND following_id=?",(session["uid"],uid)).fetchone(); is_f=r is not None
    c.close(); return jsonify({"followers":n,"following":f,"is_following":is_f})
@app.route("/api/follow-list/<int:uid>")
def follow_list(uid):
    c=db(); rows=c.execute("SELECT users.id, users.username, users.is_king FROM follows JOIN users ON users.id=follows.following_id WHERE follows.follower_id=?",(uid,)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/followers-list/<int:uid>")
def followers_list(uid):
    c=db(); rows=c.execute("SELECT users.id, users.username, users.is_king FROM follows JOIN users ON users.id=follows.follower_id WHERE follows.following_id=?",(uid,)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/chat/<int:oid>")
def chat_v15(oid):
    if "uid" not in session: return jsonify([])
    me=session["uid"]; c=db(); blocked=c.execute("SELECT * FROM blocks WHERE (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)",(me,oid,oid,me)).fetchone()
    if blocked: c.close(); return jsonify({"blocked":True})
    rows=c.execute("SELECT * FROM messages WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?) ORDER BY created_at ASC",(me,oid,oid,me)).fetchall(); out=[]
    for r in rows:
        d=dict(r); d["mine"]=(r["sender_id"]==me); reacts=c.execute("SELECT emoji, COUNT(*) as n FROM message_reactions WHERE message_id=? GROUP BY emoji",(r["id"],)).fetchall(); d["reactions"]=[{"emoji":x["emoji"],"count":x["n"]} for x in reacts]; my_react=c.execute("SELECT emoji FROM message_reactions WHERE message_id=? AND user_id=?",(r["id"],me)).fetchone(); d["my_reaction"]=my_react["emoji"] if my_react else ""; out.append(d)
    c.close(); return jsonify(out)
@app.route("/api/message", methods=["POST"])
def msg_v15():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; to=int(d.get("to",1))
    if to==session["uid"]: return jsonify({"error":"ما تقدر تراسل نفسك"}),400
    c=db(); blocked=c.execute("SELECT * FROM blocks WHERE (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)",(session["uid"],to,to,session["uid"])).fetchone()
    if blocked: c.close(); return jsonify({"error":"محظور"}),400
    reply_text=""
    if d.get("reply_to"):
        r=c.execute("SELECT text, media_name FROM messages WHERE id=?",(int(d.get("reply_to")),)).fetchone()
        if r: reply_text=r["text"] or r["media_name"] or "رسالة"
    c.execute("INSERT INTO messages(sender_id,receiver_id,text,created_at,reply_to_text,media_url,media_type,media_name) VALUES(?,?,?,?,?,?,?,?)",(session["uid"],to,d.get("text",""),int(time.time()),reply_text,d.get("media_url",""),d.get("media_type",""),d.get("media_name",""))); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/message/react", methods=["POST"])
def react_msg():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; mid=int(d.get("message_id",0)); emoji=d.get("emoji","❤️"); c=db(); old=c.execute("SELECT * FROM message_reactions WHERE message_id=? AND user_id=?",(mid,session["uid"])).fetchone()
    if old and old["emoji"]==emoji: c.execute("DELETE FROM message_reactions WHERE message_id=? AND user_id=?",(mid,session["uid"]))
    else: c.execute("INSERT OR REPLACE INTO message_reactions(message_id,user_id,emoji) VALUES(?,?,?)",(mid,session["uid"],emoji))
    c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/block/<int:bid>", methods=["POST"])
def block_v18(bid):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    c=db()
    try: c.execute("INSERT INTO blocks(blocker_id,blocked_id) VALUES(?,?)",(session["uid"],bid)); c.commit()
    except: pass
    finally: c.close()
    return jsonify({"ok":True})
@app.route("/api/unblock/<int:bid>", methods=["POST"])
def unblock_v18(bid):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    c=db(); c.execute("DELETE FROM blocks WHERE blocker_id=? AND blocked_id=?",(session["uid"],bid)); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/report", methods=["POST"])
def rep_v18():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO reports(reporter_id,reported_id,reason,created_at) VALUES(?,?,?,?)",(session["uid"],int(d.get("reported_id",0)),d.get("reason",""),int(time.time()))); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/admin/reports")
def admin_reports():
    if "uid" not in session: return jsonify([])
    if not is_admin_approved(): return jsonify([])
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not u or u["is_king"]!=1: return jsonify([])
    c=db(); rows=c.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/story-real", methods=["POST"])
def story_real():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO stories(user_id,text,media_url,media_type,created_at) VALUES(?,?,?,?,?)",(session["uid"],d.get("caption",""),d.get("media_url",""),d.get("media_type",""),int(time.time()))); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/stories-real")
def stories_real():
    cutoff=int(time.time())-86400; c=db(); c.execute("DELETE FROM stories WHERE created_at<?",(cutoff,)); c.commit(); rows=c.execute("SELECT stories.*, users.username, users.avatar FROM stories JOIN users ON users.id=stories.user_id WHERE stories.created_at>? ORDER BY stories.created_at DESC",(cutoff,)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/call-start", methods=["POST"])
def call_start():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO calls(caller_id,receiver_id,type,created_at) VALUES(?,?,?,?)",(session["uid"],int(d.get("to",1)),d.get("type","audio"),int(time.time()))); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/admin/add", methods=["POST"])
def admin_add():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not u or u["is_king"]!=1: return jsonify({"error":"الملك فقط"}),403
    return jsonify({"ok":True})
@app.route("/api/daily-gift", methods=["POST"])
def daily_gift():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    uid=session["uid"]; today=time.strftime("%Y-%m-%d"); c=db(); c.execute("INSERT OR IGNORE INTO points(user_id, points, views) VALUES(?,?,?)",(uid,0,0)); r=c.execute("SELECT * FROM points WHERE user_id=?",(uid,)).fetchone()
    if r and r["last_daily"]==today: c.close(); return jsonify({"error":"قد اخذت هديتك اليوم - ارجع بكرة 🎁"})
    gift=random.randint(100,500); c.execute("UPDATE points SET points=points+?, last_daily=? WHERE user_id=?",(gift,today,uid)); c.commit(); c.close(); return jsonify({"ok":True,"gift":gift,"msg":f"🎁 هديتك اليومية: +{gift} نقطة!"})
@app.route("/api/admin/give-badge", methods=["POST"])
def give_badge():
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone()
    if not u or u["is_king"]!=1: c.close(); return jsonify({"error":"الملك فقط"}),403
    d=request.json or {}; target=int(d.get("user_id",0)); badge=d.get("badge","vip"); c.execute("INSERT OR IGNORE INTO user_badges(user_id) VALUES(?)",(target,))
    if badge=="vip": c.execute("UPDATE user_badges SET is_vip=1 WHERE user_id=?",(target,))
    if badge=="verified": c.execute("UPDATE user_badges SET is_verified=1 WHERE user_id=?",(target,))
    if badge=="remove_vip": c.execute("UPDATE user_badges SET is_vip=0 WHERE user_id=?",(target,))
    if badge=="remove_verified": c.execute("UPDATE user_badges SET is_verified=0 WHERE user_id=?",(target,))
    c.commit(); c.close(); return jsonify({"ok":True,"msg":"تم ✅"})
@app.route("/api/top-creator")
def top_creator():
    c=db(); rows=c.execute("SELECT users.id, users.username, users.avatar, (SELECT COUNT(*) FROM posts WHERE posts.user_id=users.id) as posts_count, (SELECT COALESCE(SUM(likes_count),0) FROM posts WHERE posts.user_id=users.id) as likes, (SELECT COUNT(*) FROM comments JOIN posts ON posts.id=comments.post_id WHERE posts.user_id=users.id) as comments_count, (SELECT COALESCE(SUM(views),0) FROM posts WHERE posts.user_id=users.id) as views, (SELECT COALESCE(points,0) FROM points WHERE points.user_id=users.id) as points, (SELECT is_vip FROM user_badges WHERE user_badges.user_id=users.id) as is_vip, (SELECT is_verified FROM user_badges WHERE user_badges.user_id=users.id) as is_verified FROM users ORDER BY (posts_count*10 + likes*5 + comments_count*10 + views) DESC LIMIT 3").fetchall(); c.close(); out=[]
    for r in rows:
        d=dict(r); d["score"]=(r["posts_count"]*10 + (r["likes"] or 0)*5 + (r["comments_count"] or 0)*10 + (r["views"] or 0)); out.append(d)
    return jsonify(out)
@app.route("/api/challenges")
def challenges():
    c=db(); top_video=c.execute("SELECT users.username, COUNT(*) as n FROM likes JOIN users ON users.id=likes.user_id JOIN posts ON posts.id=likes.post_id WHERE posts.type='short' GROUP BY users.id ORDER BY n DESC LIMIT 3").fetchall(); top_article=c.execute("SELECT users.username, COUNT(*) as n FROM likes JOIN users ON users.id=likes.user_id JOIN posts ON posts.id=likes.post_id WHERE posts.type='post' GROUP BY users.id ORDER BY n DESC LIMIT 3").fetchall(); top_points=c.execute("SELECT users.username, points.points FROM points JOIN users ON users.id=points.user_id ORDER BY points.points DESC LIMIT 3").fetchall(); c.close(); return jsonify({"top_video":[dict(r) for r in top_video],"top_article":[dict(r) for r in top_article],"top_points":[dict(r) for r in top_points]})
@app.route("/api/admin/warn", methods=["POST"])
def admin_warn():
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone()
    if not u or u["is_king"]!=1: c.close(); return jsonify({"error":"الملك فقط"}),403
    d=request.json or {}; target=int(d.get("user_id",0)); c.execute("INSERT OR IGNORE INTO user_badges(user_id) VALUES(?)",(target,)); c.execute("UPDATE user_badges SET warn_count = warn_count + 1 WHERE user_id=?",(target,)); c.commit(); b=c.execute("SELECT * FROM user_badges WHERE user_id=?",(target,)).fetchone(); target_user=c.execute("SELECT username FROM users WHERE id=?",(target,)).fetchone()
    if b["warn_count"]>=3:
        if b["is_verified"]:
            until=int(time.time())+86400; c.execute("INSERT OR REPLACE INTO banned_users(user_id,username,reason,until,permanent) VALUES(?,?,?,?,?)",(target,target_user["username"],"3 تحذيرات - موثق - حظر يوم بس",until,0)); c.execute("UPDATE user_badges SET warn_count=0 WHERE user_id=?",(target,)); c.commit(); c.close(); return jsonify({"ok":True,"msg":f"@{target_user['username']} موثق ✅ - 3 تحذيرات - حظر يوم بس"})
        else:
            c.execute("INSERT OR REPLACE INTO banned_users(user_id,username,reason,until,permanent) VALUES(?,?,?,?,?)",(target,target_user["username"],"3 تحذيرات - سب",0,1)); c.commit(); c.close(); return jsonify({"ok":True,"msg":f"@{target_user['username']} مو موثق - 3 تحذيرات - حظر نهائي 🚫"})
    c.commit(); c.close(); return jsonify({"ok":True,"msg":f"تحذير {b['warn_count']}/3 لـ @{target_user['username']}"})
@app.route("/api/admin/request-access", methods=["POST"])
def request_access():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not u or u["is_king"]!=1: return jsonify({"error":"مو الملك"}),403
    code=''.join(random.choices(string.digits, k=6)); SETTINGS["admin_pending"]=code; SETTINGS["admin_approved"]=False; print(f"🚨 طلب دخول للوحة الملك - الكود: {code}")
    return jsonify({"ok":True,"msg":"تم ارسال طلب الموافقة للملك - انتظر موافقتك - شوف الكود في Logs"})
@app.route("/api/admin/approve", methods=["POST"])
def approve_admin():
    d=request.json or {}; code=d.get("code","")
    if code==ADMIN_CODE or code==SETTINGS.get("admin_pending",""):
        SETTINGS["admin_approved"]=True; return jsonify({"ok":True,"msg":"✅ تمت الموافقة - هذا انت يا ملك"})
    return jsonify({"error":"الكود غلط - ما تقدر تدخل - لازم موافقة الملك"}),403
@app.route("/api/admin/cleanup", methods=["POST"])
def admin_cleanup():
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not u or u["is_king"]!=1: return jsonify({"error":"الملك فقط"}),403
    cleanup_v18(); return jsonify({"ok":True,"msg":"تم تنظيف الصور بعد 3 ايام والفيديوهات بعد يوم ✅"})
@app.route("/api/admin/diag-v17")
def diag_v17():
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك - ادخل الكود فوق"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not u or u["is_king"]!=1: return jsonify({"error":"الملك فقط"}),403
    diag={"errors":[]}
    try: c=db(); c.execute("SELECT COUNT(*) FROM users").fetchone(); c.close()
    except Exception as e: diag["errors"].append(f"قاعدة البيانات فيها خلل: {str(e)}")
    for name,url in [("Archive.org","https://archive.org"),("YTS","https://yts.mx"),("TMDB","https://api.themoviedb.org"),("RAWG","https://api.rawg.io"),("Piped","https://piped.video")]:
        try:
            r=requests.get(url, timeout=3)
            if r.status_code>=500: diag["errors"].append(f"{name} - السيرفر خربان")
        except: diag["errors"].append(f"{name} - ما يرد - السيرفر طايح")
    try:
        size=os.path.getsize(DB)/1024/1024; diag["db_size"]=f"{size:.2f} MB"
        if size>50: diag["errors"].append(f"قاعدة البيانات كبيرة {size:.1f} MB - اضغط تنظيف")
    except: pass
    diag["maintenance"]=SETTINGS["maintenance"]; diag["msg"]="كل شي تمام ✅" if not diag["errors"] else f"فيه {len(diag['errors'])} خلل"
    return jsonify(diag)
@app.route("/api/admin/stats")
def admin_stats_v18():
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not u or u["is_king"]!=1: return jsonify({"error":"الملك فقط"}),403
    c=db(); today=int(time.time())-86400; total_users=c.execute("SELECT COUNT(*) as n FROM users").fetchone()["n"]; posts_today=c.execute("SELECT COUNT(*) as n FROM posts WHERE created_at>?",(today,)).fetchone()["n"]; messages_today=c.execute("SELECT COUNT(*) as n FROM messages WHERE created_at>?",(today,)).fetchone()["n"]; stories_today=c.execute("SELECT COUNT(*) as n FROM stories WHERE created_at>?",(today,)).fetchone()["n"]; new_users_today=c.execute("SELECT COUNT(*) as n FROM users WHERE created_at>?",(today,)).fetchone()["n"]; total_posts=c.execute("SELECT COUNT(*) as n FROM posts").fetchone()["n"]; activity=c.execute("SELECT * FROM activity ORDER BY created_at DESC LIMIT 30").fetchall(); users_list=c.execute("SELECT id,username,is_king,bio,avatar,created_at FROM users ORDER BY created_at DESC").fetchall(); all_posts=c.execute("SELECT posts.*, users.username FROM posts JOIN users ON users.id=posts.user_id ORDER BY posts.created_at DESC LIMIT 50").fetchall(); banned=c.execute("SELECT * FROM banned_users").fetchall(); c.close(); return jsonify({"total_users":total_users,"posts_today":posts_today,"messages_today":messages_today,"stories_today":stories_today,"new_users_today":new_users_today,"total_posts":total_posts,"activity":[dict(r) for r in activity],"users":[dict(r) for r in users_list],"posts":[dict(r) for r in all_posts],"banned":[dict(r) for r in banned],"maintenance":SETTINGS["maintenance"],"last_error":SETTINGS["last_error"]})
@app.route("/api/admin/delete-post/<int:pid>", methods=["POST"])
def admin_delete_post(pid):
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone()
    if not u or u["is_king"]!=1: c.close(); return jsonify({"error":"الملك فقط"}),403
    c.execute("DELETE FROM posts WHERE id=?",(pid,)); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/admin/ban", methods=["POST"])
def admin_ban():
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone()
    if not u or u["is_king"]!=1: c.close(); return jsonify({"error":"الملك فقط"}),403
    d=request.json or {}; target_id=int(d.get("user_id",0)); days=int(d.get("days",0)); reason=d.get("reason","مخالفة"); target=c.execute("SELECT * FROM users WHERE id=?",(target_id,)).fetchone()
    if not target: c.close(); return jsonify({"error":"ما فيه"}),404
    if target["is_king"]==1: c.close(); return jsonify({"error":"ما تقدر تحظر الملك"}),400
    until=0 if days==0 else int(time.time())+days*86400; permanent=1 if days==0 else 0; c.execute("INSERT OR REPLACE INTO banned_users(user_id,username,reason,until,permanent) VALUES(?,?,?,?,?)",(target_id,target["username"],reason,until,permanent)); c.commit(); c.close(); log_activity(target["username"], f"تم حظره {'نهائياً' if days==0 else f'لمدة {days} يوم'}"); return jsonify({"ok":True,"msg":f"تم حظر @{target['username']} {'نهائياً' if days==0 else f'لمدة {days} يوم'} ✅"})
@app.route("/api/admin/unban/<int:uid>", methods=["POST"])
def admin_unban(uid):
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone()
    if not u or u["is_king"]!=1: c.close(); return jsonify({"error":"الملك فقط"}),403
    c.execute("DELETE FROM banned_users WHERE user_id=?",(uid,)); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/admin/delete-user/<int:uid>", methods=["POST"])
def admin_delete_user(uid):
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone()
    if not u or u["is_king"]!=1: c.close(); return jsonify({"error":"الملك فقط"}),403
    target=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    if not target: c.close(); return jsonify({"error":"ما فيه"}),404
    if target["is_king"]==1: c.close(); return jsonify({"error":"ما تقدر تحذف الملك"}),400
    c.execute("DELETE FROM posts WHERE user_id=?",(uid,)); c.execute("DELETE FROM messages WHERE sender_id=? OR receiver_id=?",(uid,uid)); c.execute("DELETE FROM stories WHERE user_id=?",(uid,)); c.execute("DELETE FROM follows WHERE follower_id=? OR following_id=?",(uid,uid)); c.execute("DELETE FROM saved WHERE user_id=?",(uid,)); c.execute("DELETE FROM banned_users WHERE user_id=?",(uid,)); c.execute("DELETE FROM users WHERE id=?",(uid,)); c.commit(); c.close(); log_activity(target["username"], "تم حذفه نهائياً"); return jsonify({"ok":True,"msg":f"تم حذف @{target['username']} نهائياً ✅"})
@app.route("/api/admin/maintenance", methods=["POST"])
def admin_maint_v18():
    if "uid" not in session: return jsonify({"error":"الملك فقط"}),403
    if not is_admin_approved(): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not u or u["is_king"]!=1: return jsonify({"error":"الملك فقط"}),403
    SETTINGS["maintenance"]=not SETTINGS["maintenance"]; return jsonify({"ok":True,"maintenance":SETTINGS["maintenance"]})
@app.route("/api/me")
def api_me():
    if "uid" not in session: return jsonify({"logged":False})
    c=db(); r=c.execute("SELECT * FROM users WHERE id=?",(session["uid"],)).fetchone(); c.close()
    if not r: return jsonify({"logged":False})
    return jsonify({"logged":True,"id":r["id"],"username":r["username"],"avatar":r["avatar"],"bio":r["bio"],"is_king":bool(r["is_king"]),"points":get_user_points(r["id"]),"views":get_user_views(r["id"])})
@app.route("/api/signup", methods=["POST"])
def api_signup():
    d=request.json or {}; u=(d.get("username") or "").strip(); p=d.get("password") or ""
    if not u or not p: return jsonify({"error":"اكتب اسم وكلمة سر"}),400
    pw=hashlib.sha256(p.encode()).hexdigest(); c=db()
    try: c.execute("INSERT INTO users(username,password,created_at) VALUES(?,?,?)",(u,pw,int(time.time()))); c.commit(); uid=c.execute("SELECT id FROM users WHERE username=?",(u,)).fetchone()["id"]; c.close(); session["uid"]=uid; session["username"]=u; log_activity(u,"سجل حساب جديد"); return jsonify({"ok":True,"username":u})
    except: c.close(); return jsonify({"error":"الاسم موجود"}),400
@app.route("/api/register", methods=["POST"])
def reg_v18():
    d=request.json or {}; u=(d.get("username") or "").lower().strip()
    if len(u)<5: return jsonify({"error":"اليوزر 5 حروف وما فوق"}),400
    pw=hashlib.sha256((d.get("password") or "").encode()).hexdigest(); c=db()
    try:
        c.execute("INSERT INTO users(username,password,created_at) VALUES(?,?,?)",(u,pw,int(time.time()))); c.commit(); uid=c.execute("SELECT id FROM users WHERE username=?",(u,)).fetchone()["id"]; c.execute("INSERT OR IGNORE INTO follows(follower_id,following_id,created_at) VALUES(?,?,?)",(uid,1,int(time.time()))); c.commit()
    except: c.close(); return jsonify({"error":"اليوزر موجود"}),400
    c.close(); log_activity(u, "سجل حساب جديد 🆕"); add_points(uid, 100, "حساب جديد"); return jsonify({"ok":True})
@app.route("/api/login", methods=["POST"])
def api_login():
    d=request.json or {}; pw=hashlib.sha256((d.get("password") or "").encode()).hexdigest(); c=db(); r=c.execute("SELECT * FROM users WHERE username=? AND password=?",((d.get("username") or "").lower().strip(),pw)).fetchone(); c.close()
    if not r: return jsonify({"error":"خطأ في الدخول"}),401
    b=check_ban(r["id"])
    if b:
        if b["permanent"]: return jsonify({"error":"انت محظور نهائياً"}),403
        else: return jsonify({"error":f"انت محظور حتى {time.strftime('%Y-%m-%d %H:%M', time.localtime(b['until']))}"}),403
    session["uid"]=r["id"]; session["username"]=r["username"]; SETTINGS["admin_approved"]=False; log_activity(r["username"],"دخل الموقع"); return jsonify({"ok":True,"username":r["username"]})
@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear(); return jsonify({"ok":True})
@app.route("/api/profile/<int:uid>")
def api_profile(uid):
    c=db(); u=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    if not u: c.close(); return jsonify({"error":"ما فيه"}),404
    followers=c.execute("SELECT COUNT(*) as n FROM follows WHERE following_id=?",(uid,)).fetchone()["n"]; following=c.execute("SELECT COUNT(*) as n FROM follows WHERE follower_id=?",(uid,)).fetchone()["n"]; pc=c.execute("SELECT COUNT(*) as n FROM posts WHERE user_id=?",(uid,)).fetchone()["n"]; c.close()
    return jsonify({"id":u["id"],"username":u["username"],"avatar":u["avatar"],"bio":u["bio"],"is_king":bool(u["is_king"]),"followers":followers,"following":following,"posts_count":pc})
@app.route("/api/profile/<int:uid>/follow-and-chat", methods=["POST"])
def api_follow(uid):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    me=session["uid"]
    if me==uid: return jsonify({"error":"هذا ملفك"}),400
    c=db()
    try: c.execute("INSERT INTO follows(follower_id,following_id,created_at) VALUES(?,?,?)",(me,uid,int(time.time()))); c.commit(); followed=True
    except: followed=True
    c.close(); return jsonify({"ok":True,"followed":followed,"can_chat":True,"chat_with":uid})
@app.route("/api/profile/<int:uid>/posts")
def api_profile_posts(uid):
    c=db(); rows=c.execute("SELECT * FROM posts WHERE user_id=? ORDER BY created_at DESC LIMIT 50",(uid,)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/post", methods=["POST"])
def api_post():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO posts(user_id,type,title,content,url,created_at) VALUES(?,?,?,?,?,?)",(session["uid"],d.get("type","post"),d.get("title",""),d.get("content",""),d.get("url",""),int(time.time()))); c.commit(); c.close(); add_points(session["uid"],50,"نشر"); return jsonify({"ok":True})
@app.route("/api/post-short-upload", methods=["POST"])
def api_post_short():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO posts(user_id,type,title,content,url,created_at) VALUES(?,?,?,?,?,?)",(session["uid"],"short",d.get("title","شورت"),d.get("content",""),d.get("video_url",""),int(time.time()))); c.commit(); c.close(); add_points(session["uid"],50,"نشر شورت"); return jsonify({"ok":True})
@app.route("/api/post/<int:pid>/like", methods=["POST"])
def api_like(pid):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    c=db()
    try:
        c.execute("INSERT INTO likes(user_id,post_id,created_at) VALUES(?,?,?)",(session["uid"],pid,int(time.time()))); c.execute("UPDATE posts SET likes_count=likes_count+1 WHERE id=?",(pid,)); c.commit(); owner=c.execute("SELECT user_id FROM posts WHERE id=?",(pid,)).fetchone()
        if owner: add_points(owner["user_id"], 10, "لايك")
        add_points(session["uid"], 5, "تفاعل")
    except: pass
    finally: c.close()
    return jsonify({"ok":True})
@app.route("/api/post/<int:pid>/view", methods=["POST"])
def api_view(pid):
    c=db(); c.execute("UPDATE posts SET views=views+1 WHERE id=?",(pid,)); owner=c.execute("SELECT user_id FROM posts WHERE id=?",(pid,)).fetchone(); c.commit(); c.close()
    if owner: add_points(owner["user_id"], 1, "مشاهدة")
    return jsonify({"ok":True})
@app.route("/api/post/<int:pid>/comment", methods=["POST"])
def comment_post_v18(pid):
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO comments(user_id, post_id, text, created_at) VALUES(?,?,?,?)",(session["uid"],pid,d.get("text",""),int(time.time()))); c.commit(); c.close(); c=db(); owner=c.execute("SELECT user_id FROM posts WHERE id=?",(pid,)).fetchone(); c.close()
    if owner: add_points(owner["user_id"], 20, "تعليق")
    add_points(session["uid"], 10, "تعليق"); return jsonify({"ok":True})
@app.route("/api/feed")
def api_feed():
    cleanup_v18(); c=db(); rows=c.execute("SELECT posts.*, users.username, users.avatar FROM posts JOIN users ON users.id=posts.user_id ORDER BY posts.created_at DESC LIMIT 50").fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/search")
def api_search():
    q=request.args.get("q",""); fixed=fix_search(q); results=global_search(q); return jsonify({"fixed":fixed,"results":results,"query":q})
@app.route("/api/search-users")
def api_search_users():
    q=request.args.get("q","").strip().lower().replace("@","")
    if not q: return jsonify([])
    c=db(); rows=c.execute("SELECT id,username,avatar,bio,is_king FROM users WHERE username LIKE ? LIMIT 20",(f"%{q}%",)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/search-movie")
def api_search_movie():
    q=request.args.get("q","").strip()
    if not q: return jsonify({"found":False,"msg":"اكتب اسم الفيلم"})
    results=get_real_movies(q)
    filtered=[r for r in results if q.lower() in r["title"].lower() or difflib.SequenceMatcher(None, q.lower(), r["title"].lower()).ratio()>0.4]
    if not filtered: return jsonify({"found":False,"msg":f"❌ الفيلم '{q}' مو موجود في المواقع المجانية - لا نكذب عليك - جرب فيلم ثاني من 2023 أو 2024","results":[]})
    return jsonify({"found":True,"msg":f"✅ لقينا {len(filtered)} فيلم","results":filtered})
@app.route("/api/list-real")
def list_real():
    year=request.args.get("year","2024"); results=get_real_movies(year)
    if not results: return jsonify({"found":False,"msg":f"ما فيه افلام مجانية حقيقية لـ {year} - جرب 2023 أو 2024","results":[]})
    return jsonify({"found":True,"results":results})
@app.route("/api/list")
def api_list():
    if SETTINGS["maintenance"]: return jsonify([])
    t=request.args.get("type","movies"); cat=request.args.get("cat","سيارات")
    if t=="games": return jsonify(get_all_games(cat))
    return jsonify([])
@app.route("/api/find-game")
def api_find_game():
    q=request.args.get("q",""); qq=urllib.parse.quote(q); return jsonify({"url":f"https://apkpure.com/search?q={qq}"})
@app.route("/api/movies/<int:year>")
def api_movies_year(year): return jsonify(get_real_movies(year))
@app.route("/api/games/<cat>")
def api_games(cat): return jsonify(get_all_games(cat))
@app.route("/api/stories")
def api_stories():
    c=db(); rows=c.execute("SELECT stories.*, users.username, users.avatar FROM stories JOIN users ON users.id=stories.user_id ORDER BY stories.created_at DESC LIMIT 30").fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/story", methods=["POST"])
def api_story():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO stories(user_id,text,created_at,media_url,media_type) VALUES(?,?,?,?,?)",(session["uid"],d.get("text",""),int(time.time()),d.get("media_url",""),d.get("media_type",""))); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/users")
def api_users():
    c=db(); rows=c.execute("SELECT id,username,avatar,is_king,bio FROM users ORDER BY is_king DESC").fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/messages/<int:uid>")
def api_get_messages(uid):
    if "uid" not in session: return jsonify([])
    me=session["uid"]; c=db(); rows=c.execute("SELECT * FROM messages WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?) ORDER BY created_at ASC LIMIT 100",(me,uid,uid,me)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/messages", methods=["POST"])
def api_send_message():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db(); c.execute("INSERT INTO messages(sender_id,receiver_id,text,created_at,reply_to_text,media_url,media_type,media_name) VALUES(?,?,?,?,?,?,?,?)",(session["uid"],d.get("receiver_id"),d.get("text",""),int(time.time()),d.get("reply_to",""),d.get("media_url",""),d.get("media_type",""),d.get("media_name",""))); c.commit(); c.close(); return jsonify({"ok":True})
@app.route("/api/save", methods=["POST"])
def api_save():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    d=request.json or {}; c=db()
    try: c.execute("INSERT INTO saved(user_id,item_title,item_type,item_url,created_at) VALUES(?,?,?,?,?)",(session["uid"],d.get("title",""),d.get("type",""),d.get("url",""),int(time.time()))); c.commit()
    except: pass
    finally: c.close()
    return jsonify({"ok":True})
@app.route("/api/saved")
def api_saved():
    if "uid" not in session: return jsonify([])
    c=db(); rows=c.execute("SELECT * FROM saved WHERE user_id=? ORDER BY created_at DESC",(session["uid"],)).fetchall(); c.close(); return jsonify([dict(r) for r in rows])
@app.route("/api/check-rewards")
def api_rewards():
    if "uid" not in session: return jsonify({"error":"سجل دخول"}),401
    uid=session["uid"]; pts=get_user_points(uid); views=get_user_views(uid); c=db(); c.execute("INSERT OR IGNORE INTO user_badges(user_id) VALUES(?)",(uid,)); b=c.execute("SELECT * FROM user_badges WHERE user_id=?",(uid,)).fetchone(); unlocked=[]
    if (views>=10000 or pts>=1000000) and not (b["is_vip"] and b["is_verified"]):
        c.execute("UPDATE user_badges SET is_vip=1, is_verified=1 WHERE user_id=?",(uid,)); c.commit(); unlocked=["VIP 👑","توثيق ✅"]
    c.close(); return jsonify({"points":pts,"views":views,"need_points":max(0,1000000-pts),"need_views":max(0,10000-views),"unlocked":unlocked,"is_vip":b["is_vip"],"is_verified":b["is_verified"]})
@app.route("/api/claim-daily", methods=["POST"])
def api_daily(): return daily_gift()
@app.route("/api/admin-request", methods=["POST"])
def api_admin_req():
    SETTINGS["admin_pending"]="طلب دخول"; return jsonify({"ok":True,"msg":"📩 تم ارسال طلب للملك"})
@app.route("/api/admin-approve", methods=["POST"])
def api_admin_approve():
    d=request.json or {}
    if d.get("code")==ADMIN_CODE: SETTINGS["admin_approved"]=True; return jsonify({"ok":True})
    return jsonify({"error":"كود الملك غلط"}),403
@app.route("/api/admin-stats")
def api_admin_stats_v24():
    if not SETTINGS.get("admin_approved"): return jsonify({"error":"لازم موافقة الملك"}),403
    c=db(); uc=c.execute("SELECT COUNT(*) as n FROM users").fetchone()["n"]; pc=c.execute("SELECT COUNT(*) as n FROM posts").fetchone()["n"]; mc=c.execute("SELECT COUNT(*) as n FROM messages").fetchone()["n"]; c.close()
    return jsonify({"users":uc,"posts":pc,"messages":mc,"maintenance":SETTINGS["maintenance"],"last_error":SETTINGS["last_error"]})
@app.route("/api/toggle-maintenance", methods=["POST"])
def api_maint_v24():
    if not SETTINGS.get("admin_approved"): return jsonify({"error":"لازم موافقة"}),403
    SETTINGS["maintenance"]=not SETTINGS["maintenance"]; return jsonify({"maintenance":SETTINGS["maintenance"]})
@app.route("/api/cleanup", methods=["POST"])
def api_cleanup():
    cleanup_v18(); return jsonify({"ok":True})
@app.before_request
def check_maintenance_and_cleanup():
    if SETTINGS["maintenance"] and request.path.startswith("/api/list"):
        return jsonify({"error":"maintenance"}),503
    if random.randint(1,100)==1: cleanup_v18()
HOME = """<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Amad World V25</title><style>
body{font-family:sans-serif;background:#f0f2f5;margin:0;padding:10px} header{background:#fff;padding:15px;border-radius:15px;text-align:center} .card{background:#fff;padding:14px;margin:10px 0;border-radius:15px} button{background:#00aaff;color:#fff;border:0;padding:9px 15px;border-radius:20px;margin:3px;font-weight:bold} button.red{background:#ff3333} button.orange{background:#ff8800} button.green{background:#00cc66} button.purple{background:#9b59b6} button.year{background:#FFD700;color:#000} input,select,textarea{padding:10px;width:90%;margin:5px;border-radius:10px;border:1px solid #ddd} #reelsSwipe{height:82vh;overflow-y:scroll;scroll-snap-type:y mandatory;border-radius:15px;background:#000;margin:10px 0;display:none} .reelItem{height:82vh;scroll-snap-align:start;background:#000;display:flex;flex-direction:column;justify-content:center;align-items:center;color:#fff;padding:10px;position:relative} .reelItem iframe{width:100%;height:62vh;border-radius:12px;border:0} .chatbox{height:260px;overflow:auto;background:#f5f5f5;padding:10px;border-radius:10px} .msg{padding:8px;margin:5px;border-radius:10px;background:#fff} .msg.mine{background:#d8f0ff;text-align:left} .playerBox{background:#000;padding:10px;border-radius:15px;text-align:center;color:#fff} .playerBox iframe{width:100%;height:260px;border-radius:12px;border:0} .grid{display:grid;grid-template-columns:1fr 1fr;gap:10px} .item{background:#f9f9f9;padding:10px;border-radius:12px;text-align:center} .avatar{font-size:60px;text-align:center} .profileTabs button{background:#eee;color:#000} .profileTabs button.active{background:#00aaff;color:#fff}
</style></head><body>
<div id="maintenanceBanner" style="display:none;background:red;color:#fff;padding:15px;text-align:center;border-radius:15px"><h2>🚨 الموقع قيد الصيانة 🚨</h2><p>الملك يصلح الموقع الآن 👑</p></div>
<header><div style="font-size:32px">👑</div><h1>Amad World V25</h1><p>الملك 👑 - V18 الكامل + V20 + V21 + V24 - كل العاب العالم + كل الافلام مجاناً</p><button onclick="window.location.href='/login'">تسجيل الدخول</button><button onclick="openProfile()">👤 ملفي الشخصي</button></header>
<div id="topCreatorBar" style="background:linear-gradient(90deg,#FFD700,#FFA500);padding:12px;border-radius:15px;text-align:center;font-weight:bold;margin:10px 0">🔥 جاري تحميل صانع المحتوى الأول...</div>
<div class="card" style="border:2px solid #00aaff;background:#f0f9ff"><h3>🌍 كل العاب العالم + كل الأفلام مجاناً - في مكان واحد</h3><p>احنا ما نحط شي في سيرفرنا، احنا نجيب لك من مواقع موثوقة، وتشغلها من داخل Amad World.</p><button onclick="loadGamesCat('سيارات')">🎮 كل الألعاب المجانية</button><button onclick="showSection('movies')">🎬 كل الأفلام المجانية</button><p style="font-size:12px;color:#888">الألعاب من: Steam - itch.io - CrazyGames - Poki - Kongregate | الأفلام من: Archive.org - Tubi - Plex - Pluto TV</p></div>
<div class="card" style="border:2px solid gold;background:#fffbe6"><h3>👑 كيف تحصل على VIP وتوثيق مجاناً؟</h3><p>🎁 <b>اذا حصلت على 10000 مشاهدة</b>، أو <b>جمعت 1000000 نقطة</b>، تحصل على <b>VIP 👑 + توثيق ✅ مجاناً</b></p><p>📊 نقاطك: <span id="myPoints">0</span> | 👀 مشاهداتك: <span id="myViews">0</span> | باقي لك: <span id="needPoints"></span></p><button class="green" onclick="claimDaily()">🎁 خذ هديتك اليومية - نقاط</button><button onclick="checkRewards()">🔍 تحقق هل تستحق VIP؟</button><p id="rewardMsg"></p></div>
<div class="card"><h3>🏆 التحديات - على نقاط</h3><div id="challengesBox">جاري تحميل التحديات...</div></div>
<div class="card"><h3>🔍 البحث - عن المستخدمين والافلام والالعاب - بدون كذب</h3><input id="searchInput" placeholder="ابحث عن شخص @ahmed - او فيلم - او لعبة..."><button onclick="doSearch()">🔍 بحث</button><button onclick="searchUsers()">👤 بحث عن اشخاص</button><button class="purple" onclick="voiceSearch()">🎤 بحث صوتي</button><button onclick="searchMovieReal()">🎬 بحث فيلم حقيقي فقط</button><p id="searchFix" style="font-size:12px;color:#888"></p><div id="searchResults"></div><div id="searchUsersResults"></div></div>
<div id="profileBox" class="card" style="display:none"><div class="avatar" id="profileAvatar">👑</div><img id="myAvatarPreview" src="" style="width:80px;height:80px;border-radius:50%;object-fit:cover;display:none;margin:auto"><h2 id="profileUsername">@amad</h2><p id="profileBio">البايو...</p><p id="profileStats">المتابعين: 0 | يتابع: 0 | المنشورات: 0</p><div id="profileActions" style="margin:10px 0"><button id="profileFollowBtn" class="green" onclick="followProfileUser()">+ متابعة</button><button id="profileChatBtn" style="display:none" class="purple" onclick="chatFromProfile()">💬 مراسلة</button></div><div><h4>👤 صورة البروفايل - من الاستوديو</h4><label style="background:#eee;padding:10px;border-radius:15px;display:inline-block;cursor:pointer">📷 اختر صورة من الاستوديو <input type="file" id="avatarFile" accept="image/*" style="display:none" onchange="uploadAvatar()"></label></div><div><input id="editBio" placeholder="البايو..."><button class="green" onclick="saveBio()">حفظ البايو</button></div><div><select id="editAvatar"><option>👑</option><option>😎</option><option>🔥</option><option>⚽</option><option>🎮</option><option>🍥</option><option>🦸</option><option>😂</option></select><button onclick="saveAvatar()">حفظ صورة البروفايل - ايموجي</button></div><div class="profileTabs"><button id="tabPosts" class="active" onclick="showProfileTab('posts')">📝 منشوراتي</button><button id="tabSaved" onclick="showProfileTab('saved')">💾 المحفوظات</button><button id="tabFollowers" onclick="showProfileTab('followers')">👥 المتابعين</button><button id="tabFollowing" onclick="showProfileTab('following')">👤 اللي اتابعهم</button></div><div id="profileContent"></div><hr><h4>📝 انشر شي جديد - مقال او شورت</h4><select id="postType"><option value="post">📝 مقال / منشور</option><option value="short">🎞️ شورت</option></select><input id="postTitle" placeholder="عنوان المنشور"><textarea id="postContent" placeholder="اكتب مقالك هنا..."></textarea><input id="postUrl" placeholder="رابط فيديو الشورت - من يوتيوب"><button class="green" onclick="addPost()">+ نشر</button><hr><h4>🎞️ نشر شورت - من الاستوديو</h4><input id="shortTitle" placeholder="عنوان الشورت"><label style="background:#eee;padding:10px;border-radius:15px;display:inline-block;cursor:pointer">🎥 اختر فيديو من الاستوديو <input type="file" id="shortFile" accept="video/*" style="display:none" onchange="uploadShort()"></label><p id="shortCompressStatus"></p></div>
<div class="card"><h3>👑 الملك @amad 👑 VIP</h3><p id="kingFollowers">المتابعين: ...</p><button id="followKingBtn" onclick="followKing()">+ متابعة الملك 👑</button><button onclick="chatKing()">💬 راسل الملك</button><button onclick="loadMyFollowers()">👥 من يتابعني</button><div id="myFollowersBox"></div></div>
<div class="card"><h3>📸 ستوريات - حقيقية - صورة / فيديو + كلام فوقها - ضغط ذكي</h3><div id="storyBarReal" style="display:flex;gap:10px;overflow-x:auto"></div><input id="storyCaption" placeholder="اكتب كلام فوق الصورة..."><label style="background:#eee;padding:10px;border-radius:15px;display:inline-block;cursor:pointer">📷 صورة من الاستوديو <input type="file" id="storyImage" accept="image/*" style="display:none" onchange="postStory('image')"></label><label style="background:#eee;padding:10px;border-radius:15px;display:inline-block;cursor:pointer">🎥 فيديو من الاستوديو - يضغط تلقائيا <input type="file" id="storyVideo" accept="video/*" style="display:none" onchange="postStory('video')"></label><p id="storyCompressStatus"></p></div>
<div class="card"><h3>🎬 أقسامنا - افلام حقيقية فقط - لو مو موجود بنقول مو موجود</h3><button onclick="showSection('movies')">🎬 أفلام</button><button onclick="showSection('series')">📺 مسلسلات</button><button onclick="showSection('anime')">🍥 أنميات</button><button onclick="showSection('games')">🎮 ألعاب</button><button onclick="loadReels()">🎞️ ريلزات - ملايين الشورتات + شعارنا</button></div>
<div id="yearsBar" class="card" style="display:none"><h3 id="yearsTitle">اختر العام</h3><div id="yearsBtns"></div><p style="font-size:12px;color:#888">الصدق: الافلام الجديدة 2026 عليها حقوق، الموجود مجانا اغلبها 2023 و 2024 و اقدم - من Archive.org</p></div>
<div id="gamesBar" class="card" style="display:none"><h3>اختر قسم الألعاب - كل العاب العالم المجانية</h3><div><button onclick="loadGamesCat('سيارات')">🚗 سيارات</button><button onclick="loadGamesCat('كرة قدم')">⚽ كرة قدم</button><button onclick="loadGamesCat('حرب')">🔫 حرب</button><button onclick="loadGamesCat('ذكاء')">🧠 ذكاء</button><button onclick="loadGamesCat('بنات')">👗 بنات</button><button onclick="loadGamesCat('اكشن')">💥 اكشن</button></div><p style="font-size:12px">الألعاب من Steam - itch.io - CrazyGames - Poki - تشتغل من داخل موقعنا</p></div>
<div id="player" class="card playerBox" style="display:none"><h3 id="playerTitle">Amad World Player</h3><iframe id="playerFrame" src="" allowfullscreen></iframe><p id="playerDesc"></p><p>⭐ <span id="playerRating"></span> | ▶️ مشغل Amad World</p><button onclick="saveCurrent()">💾 حفظ في المحفوظات</button><button class="red" onclick="closePlayer()">❌ إغلاق</button></div>
<div id="reelsSwipe"></div><div id="feed"></div>
<div class="card"><h3>💬 الدردشة - مثل انستغرام + واتساب - ملاحظات فوق + قائمة دردشات + محادثة + تفاعل + حظر</h3>
<div style="padding:12px;border-bottom:1px solid #eee"><div style="display:flex;justify-content:space-between"><b>📝 ملاحظات أصحابك - في الدردشة فقط - تختفي بعد 24 ساعة</b><button onclick="openNotesModal()">📝 ملاحظتي</button></div><div id="notesBar" style="display:flex;gap:12px;overflow-x:auto;padding:8px 0"></div></div>
<div id="chatListInstagram" style="max-height:250px;overflow-y:auto"></div>
<select id="chatUser"></select><button onclick="loadChat()">فتح المحادثة</button><button class="green" onclick="followSelected()">+ متابعة</button><button class="purple" onclick="chatWithSelected()">💬 مراسلة</button>
<div id="replyPreview" style="display:none;background:#fff3cd;padding:8px;border-radius:10px;margin:5px">↩️ رديت على: <b id="replyText"></b> <button onclick="cancelReply()">❌ الغاء الرد</button></div>
<div id="chatBox" class="chatbox">اختار شخص</div><input id="chatText" placeholder="اكتب رسالتك..."><button onclick="sendMsg()">إرسال ➤</button><br><label style="background:#eee;padding:8px;border-radius:15px;display:inline-block;margin:5px;cursor:pointer">📷 صورة <input type="file" id="chatImage" accept="image/*" style="display:none" onchange="sendMedia('image')"></label><label style="background:#eee;padding:8px;border-radius:15px;display:inline-block;margin:5px;cursor:pointer">🎥 فيديو <input type="file" id="chatVideo" accept="video/*" style="display:none" onchange="sendMedia('video')"></label><label style="background:#eee;padding:8px;border-radius:15px;display:inline-block;margin:5px;cursor:pointer">📁 ملف <input type="file" id="chatFile" style="display:none" onchange="sendMedia('file')"></label><br><button class="red" onclick="blockUser()">🚫 حظر</button><button class="orange" onclick="unblockUser()">✅ فك حظر</button><button class="orange" onclick="reportUser()">⚠️ إبلاغ</button><br><button class="purple" onclick="startCall('audio')">📞 اتصال صوتي</button><button class="purple" onclick="startCall('video')">📹 اتصال فيديو</button></div>
<div id="callBox" class="card" style="display:none;background:#000;color:#fff;text-align:center"><h3>📞 مكالمة</h3><video id="localVideo" autoplay muted playsinline style="width:45%"></video><p id="callStatus"></p><button class="red" onclick="endCall()">❌ انهاء</button></div>
<div id="notesModal" style="display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,0.6);z-index:999;justify-content:center;align-items:center"><div style="background:#fff;padding:20px;border-radius:20px;width:90%;max-width:350px;text-align:center"><h3>📝 ملاحظتي</h3><input id="noteInput" placeholder="اكتب ملاحظتك..." maxlength="60"><br><button class="green" onclick="saveNote()">✅ نشر</button><button onclick="closeNotesModal()">❌ إلغاء</button></div></div>
<div class="card" style="border:3px solid red"><h3>🔐 حماية لوحة الملك - حتى لو دخل بايميل الملك وكلمة سره، ما يدخل الا بموافقتك</h3><p>الكود السري في Render -> Environment Variables -> ADMIN_CODE - بس انت تعرفه - ما حد يشوفه</p><button onclick="requestAccess()">📩 طلب دخول للوحة الملك</button><input id="approveCode" placeholder="كود الموافقة - بس الملك يعرفه"><button class="green" onclick="approveAccess()">✅ هذا انا - ادخل</button><p id="approveMsg"></p></div>
<div class="card" style="border:3px solid gold"><h3>👑 لوحة تحكم الملك - V25 - كاملة</h3><p id="adminStats" style="background:#f9f9f9;padding:10px;border-radius:10px">جاري تحميل الاحصائيات... - الملك فقط - لازم موافقة الملك</p><button class="orange" onclick="loadAdminStats()">🔄 تحديث لوحة التحكم</button><button class="orange" onclick="loadDiag()">🔍 فحص الخلل - وين الخلل بالضبط؟</button><button class="green" onclick="cleanupImages()">🧹 تنظيف - الصور 3 ايام والفيديوهات يوم واحد</button><br><br><button class="red" style="padding:15px 25px;font-size:18px" onclick="toggleMaintenance()">🚨 زر الطوارئ - وقف الموقع / تشغيل الموقع</button><p id="maintStatus">الموقع: شغال ✅</p><p id="diagBox">الخوارزميات: جاهزة - اضغط فحص الخلل</p><hr><h4>👑 اعطاء VIP وتوثيق - الموثق لو سب 3 مرات ما ينحظر نهائي</h4><div id="adminBadgeUsers"></div><hr><h4>👥 كل المستخدمين</h4><div id="adminUsers"></div><hr><h4>📝 كل المنشورات</h4><div id="adminPosts"></div><hr><h4>🚫 المحظورين</h4><div id="adminBanned"></div><hr><h4>📋 من دخل - من خرج</h4><div id="adminActivity"></div><hr><input id="newTitle" placeholder="عنوان"><input id="newUrl" placeholder="رابط الفيديو"><button onclick="kingAdd()">+ نشر Shorts</button><br><button class="orange" onclick="loadReports()">📋 البلاغات</button><div id="reportsBox"></div></div>
<script>
let currentChat=1, localStream=null, myId=null, currentItem=null, profileTab='posts', profileUserId=null, replyToId=null, reelsPage=1, reelsLoading=false;
async function loadMe(){let r=await fetch('/api/me'); if(r.ok){let j=await r.json(); if(j.logged){myId=j.id; profileUserId=j.id; document.getElementById('myPoints').innerText=j.points; document.getElementById('myViews').innerText=j.views;}} loadFeed(); loadUsers(); loadStoriesReal(); loadNotes(); loadChatListInstagram(); loadKingFollowers();}
async function doSearch(){let q=document.getElementById('searchInput').value; if(!q) return; document.getElementById('searchResults').innerHTML='جاري البحث...'; let r=await fetch('/api/search?q='+encodeURIComponent(q)); let j=await r.json(); if(!j.results.length){document.getElementById('searchResults').innerHTML='❌ مو موجود - لا نكذب عليك'; return;} let h=''; j.results.forEach(x=>{h+=`<div class="item"><b>${x.type} - ${x.title}</b><p>${x.desc}</p>${x.url?`<button onclick="playMovie('${x.url}','${x.title}')">▶️ تشغيل من مشغلنا</button>`:''} ${x.can_download?`<button class="green" onclick="downloadMovie('${x.download_url}','${x.title}')">⬇️ تحميل</button>`:''}</div>`}); document.getElementById('searchResults').innerHTML=h;}
async function searchUsers(){let q=document.getElementById('searchInput').value; if(!q) return; let r=await fetch('/api/search-users?q='+encodeURIComponent(q)); let j=await r.json(); let h=''; j.forEach(u=>{let av = u.avatar && u.avatar.startsWith('data:') ? `<img src="${u.avatar}" style="width:40px;height:40px;border-radius:50%;object-fit:cover">` : u.avatar; h+=`<div class="item">${av} <b>@${u.username} ${u.is_king?'👑':''}</b><p>${u.bio||''}</p><button onclick="openOtherProfile(${u.id})">فتح ملفه</button><button onclick="followUser(${u.id})">+ متابعة</button></div>`}); document.getElementById('searchUsersResults').innerHTML=h||'❌ ما لقينا شخص بهذا الاسم';}
async function followUser(id){let r=await fetch('/api/profile/'+id+'/follow-and-chat',{method:'POST'}); if(r.ok) alert('تابعت ✅'); else alert('سجل دخول');}
async function searchMovieReal(){let q=document.getElementById('searchInput').value; if(!q) return; document.getElementById('searchResults').innerHTML='جاري البحث في كل المواقع المجانية...'; let r=await fetch('/api/search-movie?q='+encodeURIComponent(q)); let j=await r.json(); if(!j.found){document.getElementById('searchResults').innerHTML=j.msg; return;} let h=`<p>${j.msg}</p>`; j.results.forEach(x=>{h+=`<div class="item"><b>${x.title}</b><p>${x.desc}</p><p>${x.server}</p><button onclick="playMovie('${x.url}','${x.title}')">▶️ شاهد من مشغل Amad World</button> ${x.can_download?`<button class="green" onclick="downloadMovie('${x.download_url}','${x.title}')">⬇️ تحميل</button>`:`<p style="font-size:12px;color:#888">للمشاهدة فقط - ما يدعم تحميل</p>`}</div>`}); document.getElementById('searchResults').innerHTML=h;}
function voiceSearch(){if(!('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)){alert('استخدم Chrome'); return;} let Rec = window.SpeechRecognition || window.webkitSpeechRecognition; let rec=new Rec(); rec.lang='ar-SA'; rec.onresult=function(e){document.getElementById('searchInput').value=e.results[0][0].transcript; doSearch();}; rec.start(); alert('🎤 تكلم الآن...');}
async function compressVideoSmart(file){return new Promise((resolve)=>{let video=document.createElement('video'); video.muted=true; video.playsInline=true; let url=URL.createObjectURL(file); video.src=url; video.onloadedmetadata=async ()=>{if(file.size < 5*1024*1024){ let r=new FileReader(); r.onload=()=>resolve(r.result); r.readAsDataURL(file); return; } let stream=video.captureStream ? video.captureStream() : video.mozCaptureStream(); if(!stream || !window.MediaRecorder){ let r=new FileReader(); r.onload=()=>resolve(r.result); r.readAsDataURL(file); return; } let chunks=[]; let bitrate = video.videoWidth>=1080 ? 2500000 : video.videoWidth>=720 ? 1500000 : 800000; let recorder=new MediaRecorder(stream,{mimeType:'video/webm;codecs=vp9',videoBitsPerSecond:bitrate}); recorder.ondataavailable=e=>{if(e.data.size) chunks.push(e.data);}; recorder.onstop=()=>{let blob=new Blob(chunks,{type:'video/webm'}); let reader=new FileReader(); reader.onload=()=>resolve(reader.result); reader.readAsDataURL(blob);}; video.play(); recorder.start(); video.onended=()=>{recorder.stop();}; setTimeout(()=>{if(recorder.state=='recording') recorder.stop(); video.pause();}, 60000);};});}
async function uploadAvatar(){let file=document.getElementById('avatarFile').files[0]; if(!file) return; let img=new Image(); let reader=new FileReader(); reader.onload=function(e){img.onload=async function(){let canvas=document.createElement('canvas'); let max=200; let w=img.width, h=img.height; if(w>h){if(w>max){h=h*max/w; w=max;}} else {if(h>max){w=w*max/h; h=max;}} canvas.width=w; canvas.height=h; canvas.getContext('2d').drawImage(img,0,0,w,h); let compressed=canvas.toDataURL('image/jpeg',0.8); document.getElementById('myAvatarPreview').src=compressed; document.getElementById('myAvatarPreview').style.display='block'; let r=await fetch('/api/profile/avatar-upload',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({avatar_url:compressed})}); if(r.ok) alert('تم تغيير صورة البروفايل من الاستوديو ✅'); else alert('الصورة كبيرة');}; img.src=e.target.result;}; reader.readAsDataURL(file);}
async function uploadShort(){let file=document.getElementById('shortFile').files[0]; if(!file) return; document.getElementById('shortCompressStatus').innerText='⏳ جاري ضغط الفيديو بخوارزمية ذكية...'; let compressedUrl=await compressVideoSmart(file); let title=document.getElementById('shortTitle').value||'شورت جديد'; let r=await fetch('/api/post-short-upload',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:title,video_url:compressedUrl})}); if(r.ok){document.getElementById('shortCompressStatus').innerText='✅ تم نشر الشورت من الاستوديو'; alert('تم نشر الشورت ✅');} else alert('سجل دخول');}
async function openProfile(){let box=document.getElementById('profileBox'); box.style.display = box.style.display=='none' ? 'block' : 'none'; if(box.style.display=='block'){loadProfile();}}
async function loadProfile(){let r=await fetch('/api/profile/'+profileUserId); if(!r.ok){alert('سجل دخول'); return;} let j=await r.json(); document.getElementById('profileAvatar').innerText=j.avatar && j.avatar.startsWith('data:') ? '' : (j.avatar||'👑'); if(j.avatar && j.avatar.startsWith('data:')){document.getElementById('myAvatarPreview').src=j.avatar; document.getElementById('myAvatarPreview').style.display='block';} document.getElementById('profileUsername').innerText='@'+j.username+(j.is_king?' 👑':''); document.getElementById('profileBio').innerText=j.bio||'ما فيه بايو'; let isMe = profileUserId==myId; document.getElementById('profileFollowBtn').style.display = isMe ? 'none' : 'inline-block'; document.getElementById('profileChatBtn').style.display='none'; if(!isMe){let fr=await fetch('/api/followers/'+profileUserId); let fj=await fr.json(); if(fj.is_following){document.getElementById('profileFollowBtn').innerText='✅ تتابع'; document.getElementById('profileChatBtn').style.display='inline-block';} else {document.getElementById('profileFollowBtn').innerText='+ متابعة';}} document.getElementById('profileStats').innerText=`المتابعين: ${j.followers} | يتابع: ${j.following} | المنشورات: ${j.posts_count}`; document.getElementById('editBio').value=j.bio||''; let rr=await fetch('/api/check-rewards'); if(rr.ok){let jj=await rr.json(); document.getElementById('profileStats').innerText+=` | ⭐ نقاط: ${jj.points} | 👀 مشاهدات: ${jj.views} | ${jj.is_vip?'👑 VIP':''} ${jj.is_verified?'✅ موثق':''}`;} showProfileTab(profileTab);}
async function followProfileUser(){let r=await fetch('/api/profile/'+profileUserId+'/follow-and-chat',{method:'POST'}); let j=await r.json(); if(r.ok){document.getElementById('profileFollowBtn').innerText='✅ تتابع'; document.getElementById('profileChatBtn').style.display='inline-block'; alert('تابعت ✅ - ذلحين تقدر تراسله 💬');} else alert('سجل دخول');}
function chatFromProfile(){document.getElementById('chatUser').value=profileUserId; loadChat(); document.getElementById('chatBox').scrollIntoView({behavior:'smooth'});}
async function showProfileTab(tab){profileTab=tab; document.querySelectorAll('.profileTabs button').forEach(b=>b.classList.remove('active')); document.getElementById('tab'+tab.charAt(0).toUpperCase()+tab.slice(1)).classList.add('active'); let url = tab=='posts' ? '/api/profile/'+profileUserId+'/posts' : tab=='saved' ? '/api/saved' : tab=='followers' ? '/api/followers-list/'+profileUserId : '/api/follow-list/'+profileUserId; let r=await fetch(url); let j=await r.json(); let h=''; if(tab=='posts'){j.forEach(p=>{let media = p.url && p.url.startsWith('data:') ? `<video src="${p.url}" controls style="width:100%;max-height:200px;border-radius:10px"></video>` : p.url ? `<button onclick="playMovie('${p.url}','${p.title}')">▶️ شاهد</button>` : ''; h+=`<div class="item"><b>${p.type=='short'?'🎞️ شورت':'📝 مقال'} - ${p.title}</b><p>${p.content}</p><p>👀 ${p.views||0} مشاهدة | ❤️ ${p.likes_count||0} لايك</p>${media}<br><button onclick="likePost(${p.id})">❤️ لايك</button><button onclick="viewPost(${p.id})">👀 مشاهدة</button><input id="cmt${p.id}" placeholder="تعليق..."><button onclick="commentPost(${p.id})">💬 تعليق</button></div>`});} else if(tab=='saved'){j.forEach(s=>{h+=`<div class="item"><b>💾 ${s.item_title}</b><p>${s.item_type}</p><button onclick="playMovie('${s.item_url}','${s.item_title}')">فتح</button></div>`});} else {j.forEach(u=>{h+=`<div class="item" onclick="openOtherProfile(${u.id})" style="cursor:pointer">@${u.username} ${u.is_king?'👑':''} - اضغط لفتح ملفه</div>`});} document.getElementById('profileContent').innerHTML=h||'فاضي';}
function openOtherProfile(id){profileUserId=id; loadProfile();}
async function saveBio(){let b=document.getElementById('editBio').value; let r=await fetch('/api/profile/bio',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({bio:b})}); if(r.ok){alert('تم ✅'); loadProfile();} else alert('سجل دخول');}
async function saveAvatar(){let a=document.getElementById('editAvatar').value; let r=await fetch('/api/profile/avatar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({avatar:a})}); if(r.ok){alert('تم ✅'); loadProfile();}}
async function addPost(){let t=document.getElementById('postTitle').value; let c=document.getElementById('postContent').value; let u=document.getElementById('postUrl').value; let type=document.getElementById('postType').value; if(!t){alert('اكتب عنوان'); return;} let r=await fetch('/api/post',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({type:type,title:t,content:c,url:u})}); if(r.ok){alert('تم النشر ✅'); loadProfile();} else alert('سجل دخول');}
async function saveCurrent(){if(!currentItem) return; let r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:currentItem.title,type:'فيلم',url:currentItem.url})}); if(r.ok) alert('تم الحفظ 💾'); else alert('سجل دخول');}
async function showSection(sec){document.getElementById('reelsSwipe').style.display='none'; document.getElementById('player').style.display='none'; if(sec=='games'){document.getElementById('yearsBar').style.display='none'; document.getElementById('gamesBar').style.display='block'; loadGamesCat('سيارات'); return;} document.getElementById('gamesBar').style.display='none'; document.getElementById('yearsBar').style.display='block'; let years = sec=='movies' ? ['2026','2025','2024','2023','2022','2021','2020'] : ['2026','2025','2024','2023']; document.getElementById('yearsTitle').innerText = sec=='movies' ? '🎬 أفلام - اختر العام' : sec=='series' ? '📺 مسلسلات - اختر العام' : '🍥 أنميات - اختر العام'; let h=''; years.forEach(y=>{h+=`<button class="year" onclick="loadYear('${sec}','${y}')">📅 ${y}</button>`}); document.getElementById('yearsBtns').innerHTML=h; loadYear(sec, years[0]);}
async function loadYear(sec, year){document.getElementById('feed').innerHTML='جاري البحث في كل المواقع المجانية...'; let r=await fetch(`/api/list-real?year=${year}`); let j=await r.json(); if(!j.found){document.getElementById('feed').innerHTML=`<div class="card">${j.msg} - الصدق: جرب 2024 أو 2023</div>`; return;} let h=`<div class="card"><h3>🎬 أفلام ${year} - ${j.results.length} نتيجة</h3><div class="grid">`; j.results.forEach((m)=>{h+=`<div class="item"><b>${m.title}</b><p>${m.desc}</p><p>${m.server}</p><button onclick="playMovie('${m.url}','${m.title}')">▶️ شاهد من مشغل Amad World</button> ${m.can_download?`<button class="green" onclick="downloadMovie('${m.download_url}','${m.title}')">⬇️ تحميل</button>`:`<p style="font-size:12px;color:#888">للمشاهدة فقط</p>`}</div>`}); h+='</div></div>'; document.getElementById('feed').innerHTML=h;}
async function loadGamesCat(cat){document.getElementById('reelsSwipe').style.display='none'; document.getElementById('feed').innerHTML='جاري تجهيز...'; let r=await fetch(`/api/games/${encodeURIComponent(cat)}`); let j=await r.json(); let h=`<div class="card"><h3>🎮 ألعاب ${cat} - ${j.length} لعبة</h3><div class="grid">`; j.forEach((m)=>{h+=`<div class="item">${m.thumbnail?`<img src="${m.thumbnail}" style="width:100%;border-radius:10px">`:''}<b>${m.title}</b><p>⭐ ${m.rating}</p><p>${m.desc}</p><p>${m.server||''}</p><button onclick="playGame('${m.play_url}','${m.title}')">▶️ العب من داخل Amad World</button> ${m.can_download?`<button class="green" onclick="downloadGame('${m.download}','${m.title}')">⬇️ تحميل</button>`:''}</div>`}); h+='</div></div>'; document.getElementById('feed').innerHTML=h;}
async function downloadGame(url, title){if(confirm('⬇️ تحميل '+title+'\n\nالتحميل من الموقع الأصلي الموثوق، مو من سيرفرنا.')) window.open(url,'_blank');}
function playGame(url, title){currentItem={title:title,url:url}; document.getElementById('player').style.display='block'; document.getElementById('playerTitle').innerText='🎮 '+title+' - يشتغل من داخل Amad World'; document.getElementById('playerFrame').src=url; document.getElementById('playerDesc').innerText='اللعبة من موقع موثوق، بس تشتغل من داخل موقعنا'; document.getElementById('playerFrame').scrollIntoView({behavior:'smooth'});}
function playMovie(url, title){currentItem={title:title,url:url}; document.getElementById('player').style.display='block'; document.getElementById('playerTitle').innerText='🎬 '+title+' - يشتغل من مشغل Amad World'; document.getElementById('playerFrame').src=url; document.getElementById('playerDesc').innerText='الفيلم من موقع مجاني موثوق، بس يشتغل من داخل موقعنا'; document.getElementById('playerFrame').scrollIntoView({behavior:'smooth'});}
function downloadMovie(url, title){if(!url) return alert('هذا الفيلم ما يدعم تحميل - للمشاهدة فقط'); if(confirm('⬇️ تحميل '+title+'\n\nالتحميل من Archive.org الأصلي، مو من سيرفرنا.')) window.open(url,'_blank');}
function closePlayer(){document.getElementById('player').style.display='none'; document.getElementById('playerFrame').src='';}
async function loadReels(){let box=document.getElementById('reelsSwipe'); box.style.display='block'; box.innerHTML='جاري تحميل ريلزات لا نهائية...'; reelsPage=1; box.innerHTML=''; await loadMoreReels(); box.onscroll=async function(){if(box.scrollTop+box.clientHeight>=box.scrollHeight-500) await loadMoreReels();};}
async function loadMoreReels(){if(reelsLoading) return; reelsLoading=true; let box=document.getElementById('reelsSwipe'); let r=await fetch('/api/shorts-infinite?page='+reelsPage); let j=await r.json(); j.shorts.forEach(p=>{let mediaHtml=p.is_youtube?`<iframe src="${p.video_url}" allowfullscreen style="width:100%;height:62vh;border-radius:12px;border:0"></iframe>`:`<video src="${p.video_url}" controls autoplay muted loop playsinline ondblclick="doubleTapLike(this, ${p.post_id||0})" style="width:100%;height:62vh;object-fit:cover;border-radius:12px;background:#000"></video>`; let av=p.avatar&&p.avatar.startsWith&&p.avatar.startsWith('data:')?`<img src="${p.avatar}" style="width:35px;height:35px;border-radius:50%;object-fit:cover">`:p.avatar; let div=document.createElement('div'); div.className='reelItem'; div.innerHTML=`<div style="position:absolute;top:10px;left:10px;background:rgba(0,0,0,0.6);color:#fff;padding:5px 10px;border-radius:15px;z-index:10">👑 Amad World</div>${mediaHtml}<div style="position:absolute;right:10px;bottom:120px;display:flex;flex-direction:column;gap:12px;z-index:10;text-align:center"><div><button onclick="likeReel(${p.post_id||0}, this)" style="background:rgba(0,0,0,0.6);border-radius:50%;width:50px;height:50px;font-size:22px">❤️</button><p style="color:#fff;font-size:12px">${p.likes}</p></div><div><button onclick="openReelComments(${p.post_id||0})" style="background:rgba(0,0,0,0.6);border-radius:50%;width:50px;height:50px;font-size:22px">💬</button></div><div><button onclick="shareReel('${p.title}')" style="background:rgba(0,0,0,0.6);border-radius:50%;width:50px;height:50px;font-size:22px">↗️</button></div><div><button onclick="saveReel('${p.title}')" style="background:rgba(0,0,0,0.6);border-radius:50%;width:50px;height:50px;font-size:22px">💾</button></div></div><div style="margin-top:8px">${av} <b>@${p.username}</b><h4>${p.title}</h4><p>❤️ ${p.likes} | 👀 ${p.views}</p><p>⬆️ اسحب - ما تخلص ⬇️</p></div><div id="reelComments${p.post_id||0}" style="display:none;background:#fff;color:#000;padding:10px;border-radius:12px;max-height:150px;overflow:auto"></div>`; box.appendChild(div);}); reelsPage++; reelsLoading=false;}
async function likeReel(pid, btn){if(!pid) return alert('هذا شورت من يوتيوب'); await fetch('/api/post/'+pid+'/like',{method:'POST'}); btn.style.background='red'; alert('❤️ تم اللايك');}
function doubleTapLike(video, pid){if(pid) likeReel(pid, document.createElement('button')); let h=document.createElement('div'); h.innerText='❤️'; h.style.cssText='position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-size:80px;z-index:20'; video.parentElement.appendChild(h); setTimeout(()=>h.remove(),600);}
async function openReelComments(pid){if(!pid) return alert('هذا شورت من يوتيوب'); let box=document.getElementById('reelComments'+pid); box.style.display=box.style.display=='none'?'block':'none'; if(box.style.display=='block'){let r=await fetch('/api/reels/'+pid+'/comments'); let j=await r.json(); let h=''; j.forEach(c=>{h+=`<p><b>@${c.username}:</b> ${c.text}</p>`}); h+=`<input id="reelCmt${pid}" placeholder="اكتب تعليق..."><button onclick="sendReelComment(${pid})">إرسال</button>`; box.innerHTML=h||'لا تعليقات';}}
async function sendReelComment(pid){let t=document.getElementById('reelCmt'+pid).value; if(!t) return; await fetch('/api/reels/'+pid+'/comment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})}); alert('💬 تم التعليق'); openReelComments(pid);}
function shareReel(title){if(navigator.share) navigator.share({title:title,url:location.href}); else prompt('انسخ الرابط:',location.href);}
async function saveReel(title){let r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:title,type:'ريلز',url:location.href})}); if(r.ok) alert('💾 تم الحفظ'); else alert('سجل دخول');}
async function postStory(type){let input = type=='image' ? document.getElementById('storyImage') : document.getElementById('storyVideo'); let file=input.files[0]; if(!file) return; let caption=document.getElementById('storyCaption').value; let mediaUrl=''; if(type=='video'){document.getElementById('storyCompressStatus').innerText='⏳ جاري ضغط الفيديو بخوارزمية ذكية - بدون ما تأثر على الجودة...'; mediaUrl=await compressVideoSmart(file); document.getElementById('storyCompressStatus').innerText='✅ تم الضغط - الجودة نفسها';} else {let r=new FileReader(); mediaUrl=await new Promise(res=>{r.onload=()=>res(r.result); r.readAsDataURL(file);});} let r=await fetch('/api/story-real',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({media_url:mediaUrl,media_type:type,caption:caption})}); if(r.ok){alert('تم نشر الستوري ✅ - الفيديو مضغوط، الجودة نفسها'); loadStoriesReal();} else alert('سجل دخول');}
async function loadStoriesReal(){let r=await fetch('/api/stories-real'); let j=await r.json(); let h=''; j.forEach(s=>{let media = s.media_type=='video' ? `<video src="${s.media_url}" controls style="width:100%;height:150px;object-fit:cover;border-radius:12px"></video>` : s.media_url ? `<img src="${s.media_url}" style="width:100%;height:150px;object-fit:cover;border-radius:12px">` : `<div style="background:#333;color:#fff;padding:30px;border-radius:12px">${s.text}</div>`; h+=`<div style="min-width:160px;background:#fff;border-radius:15px;padding:5px;text-align:center;position:relative">${media}<div style="position:absolute;bottom:20px;left:0;right:0;color:#fff;font-weight:bold;text-shadow:1px 1px 3px #000;padding:5px">${s.text}</div><p>@${s.username}</p></div>`;}); document.getElementById('storyBarReal').innerHTML=h||'لا ستوريات - انشر انت الأول';}
async function followKing(){let r=await fetch('/api/follow/1',{method:'POST'}); let j=await r.json(); if(r.ok){alert(j.followed?'تابعت الملك 👑':'الغيت'); loadKingFollowers();} else{alert('سجل دخول')}}
async function followSelected(){let id=document.getElementById('chatUser').value; if(!id) return; let r=await fetch('/api/profile/'+id+'/follow-and-chat',{method:'POST'}); let j=await r.json(); if(r.ok){alert('تابعت ✅ - ذلحين تقدر تراسله 💬'); loadChat();} else{alert('سجل دخول')}}
async function loadKingFollowers(){let r=await fetch('/api/followers/1'); let j=await r.json(); document.getElementById('kingFollowers').innerText=`المتابعين: ${j.followers} | يتابع: ${j.following}`; document.getElementById('followKingBtn').innerText = j.is_following ? '✅ تتابع الملك' : '+ متابعة الملك 👑';}
async function loadMyFollowers(){if(!myId){alert('سجل دخول'); return;} let r=await fetch('/api/follow-list/'+myId); let j=await r.json(); let h='اللي تتابعهم: '; j.forEach(u=>{h+=`@${u.username} `}); document.getElementById('myFollowersBox').innerHTML=h||'ما تتابع احد';}
async function loadUsers(){let r=await fetch('/api/users');let j=await r.json();let s=document.getElementById('chatUser');s.innerHTML='';j.forEach(u=>{s.innerHTML+=`<option value="${u.id}">@${u.username} ${u.is_king?'👑':''}</option>`})}
function setReply(id, text){replyToId=id; document.getElementById('replyPreview').style.display='block'; document.getElementById('replyText').innerText=(text||'').slice(0,60); document.getElementById('chatText').focus();}
function cancelReply(){replyToId=null; document.getElementById('replyPreview').style.display='none';}
async function sendMsg(){let t=document.getElementById('chatText').value; if(!t && !replyToId) return; let body={to:currentChat,text:t}; if(replyToId) body.reply_to=replyToId; let r=await fetch('/api/message',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}); let jj=await r.json(); if(r.ok){document.getElementById('chatText').value=''; cancelReply(); loadChat(); loadChatListInstagram();} else alert(jj.error||'سجل دخول');}
async function sendMedia(type){let input = type=='image' ? document.getElementById('chatImage') : type=='video' ? document.getElementById('chatVideo') : document.getElementById('chatFile'); let file=input.files[0]; if(!file) return; let mediaUrl=''; if(type=='video'){mediaUrl=await compressVideoSmart(file);} else {let reader=new FileReader(); mediaUrl=await new Promise(res=>{reader.onload=()=>res(reader.result); reader.readAsDataURL(file);});} let r=await fetch('/api/message',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({to:currentChat,text:type=='image'?'📷 صورة':type=='video'?'🎥 فيديو':'📁 ملف: '+file.name,media_url:mediaUrl,media_type:type,media_name:file.name})}); if(r.ok) loadChat(); else alert('سجل دخول');}
async function loadChat(){let id=document.getElementById('chatUser').value; currentChat=id; let r=await fetch('/api/chat/'+id); let j=await r.json(); if(j.blocked){document.getElementById('chatBox').innerHTML='🚫 محظور'; return;} let h=''; j.forEach(m=>{let mediaHtml=''; if(m.media_url){if(m.media_type=='image') mediaHtml=`<br><img src="${m.media_url}" style="width:100%;max-width:200px;border-radius:10px">`; else if(m.media_type=='video') mediaHtml=`<br><video src="${m.media_url}" controls style="width:100%;max-width:200px;border-radius:10px"></video>`; else if(m.media_type=='deleted') mediaHtml=`<br><p>📷 انحذف - الصور بعد 3 ايام والفيديوهات بعد يوم واحد</p>`; else mediaHtml=`<br><a href="${m.media_url}" download="${m.media_name}">📁 تحميل ${m.media_name}</a>`;} let replyHtml = m.reply_to_text ? `<div style="background:#eee;padding:5px;border-radius:8px;font-size:12px;border-right:3px solid #00aaff">↩️ رديت على: ${m.reply_to_text.slice(0,60)}</div>` : ''; let reactHtml=''; if(m.reactions) m.reactions.forEach(x=>{reactHtml+=`<span style="background:#fff;padding:2px 6px;border-radius:15px;margin:2px">${x.emoji} ${x.count}</span>`}); h+=`<div class="msg ${m.mine?'mine':''}">${replyHtml}${m.text}${mediaHtml}<br><div style="font-size:11px;margin-top:5px"><button onclick="setReply(${m.id},'${(m.text||'').replace(/'/g,"")}')">↩️ رد</button> <button onclick="reactMsg(${m.id},'❤️')">❤️</button><button onclick="reactMsg(${m.id},'😂')">😂</button><button onclick="reactMsg(${m.id},'🔥')">🔥</button><button onclick="reactMsg(${m.id},'👍')">👍</button><button onclick="reactMsg(${m.id},'😮')">😮</button><button onclick="reactMsg(${m.id},'😢')">😢</button></div><div>${reactHtml}</div></div>`;}); document.getElementById('chatBox').innerHTML=h||'لا رسائل - ابدأ انت'; document.getElementById('chatBox').scrollTop=document.getElementById('chatBox').scrollHeight;}
async function reactMsg(id, emoji){await fetch('/api/message/react',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message_id:id,emoji:emoji})}); loadChat();}
function chatKing(){document.getElementById('chatUser').value=1;loadChat();}
function chatWithSelected(){loadChat();}
async function blockUser(){await fetch('/api/block/'+currentChat,{method:'POST'});alert('تم الحظر 🚫');loadChat();}
async function unblockUser(){await fetch('/api/unblock/'+currentChat,{method:'POST'});alert('تم فك الحظر ✅');loadChat();}
async function reportUser(){let reason=prompt('ليش تبلغ؟');if(!reason) return;await fetch('/api/report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reported_id:currentChat,reason:reason})});alert('تم البلاغ');}
async function loadReports(){let r=await fetch('/api/admin/reports');let j=await r.json();let h='';j.forEach(x=>{h+=`<div>${x.reason}</div>`});document.getElementById('reportsBox').innerHTML=h||'لا بلاغات';}
async function kingAdd(){let t=document.getElementById('newTitle').value;let u=document.getElementById('newUrl').value;let r=await fetch('/api/admin/add',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t,url:u})});if(r.ok){alert('تم النشر');loadReels()}else{alert('الملك فقط')}}
async function startCall(type){document.getElementById('callBox').style.display='block';try{localStream=await navigator.mediaDevices.getUserMedia({video:type=='video',audio:true});document.getElementById('localVideo').srcObject=localStream;document.getElementById('callStatus').innerText='✅ انت في المكالمة - الصدق: الكاميرا حقك بس';await fetch('/api/call-start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({to:currentChat,type:type})});}catch(e){document.getElementById('callStatus').innerText='❌ اسمح للكاميرا';}}
function endCall(){if(localStream) localStream.getTracks().forEach(t=>t.stop());document.getElementById('callBox').style.display='none';}
async function loadTopCreator(){let r=await fetch('/api/top-creator'); let j=await r.json(); if(j.length) document.getElementById('topCreatorBar').innerHTML=`🔥 صانع المحتوى الأول اليوم: @${j[0].username} ${j[0].is_verified?'✅':''} ${j[0].is_vip?'👑 VIP':''} - ${j[0].posts_count} منشور - ${j[0].likes} لايك - ${j[0].comments_count} تعليق - ${j[0].views} مشاهدة`;}
async function loadChallenges(){let r=await fetch('/api/challenges'); let j=await r.json(); document.getElementById('challengesBox').innerHTML=`🏆 <b>من يتفاعل اكثر مع الفيديوهات:</b> ${j.top_video.map((x,i)=>`${i+1}. @${x.username} - ${x.n} تفاعل`).join(' | ')||'ما فيه'}<br>🏆 <b>من يتفاعل اكثر مع المقالات:</b> ${j.top_article.map((x,i)=>`${i+1}. @${x.username} - ${x.n} تفاعل`).join(' | ')||'ما فيه'}<br>🏆 <b>اكثر نقاط:</b> ${j.top_points.map((x,i)=>`${i+1}. @${x.username} - ${x.points} نقطة`).join(' | ')||'ما فيه'}`;}
async function claimDaily(){let r=await fetch('/api/daily-gift',{method:'POST'}); let j=await r.json```javascript
(); alert(j.msg||j.error); checkRewards();}
async function checkRewards(){let r=await fetch('/api/check-rewards'); if(!r.ok) return; let j=await r.json(); document.getElementById('myPoints').innerText=j.points; document.getElementById('myViews').innerText=j.views; document.getElementById('needPoints').innerText=`باقي لك ${j.need_points} نقطة أو ${j.need_views} مشاهدة`; if(j.unlocked.length) document.getElementById('rewardMsg').innerText=`🎉 مبروك! حصلت على ${j.unlocked.join(' + ')} مجاناً!`;}
async function likePost(id){await fetch('/api/post/'+id+'/like',{method:'POST'}); alert('❤️ تم اللايك'); loadProfile();}
async function viewPost(id){await fetch('/api/post/'+id+'/view',{method:'POST'}); alert('👀 تمت المشاهدة'); loadProfile();}
async function commentPost(id){let t=document.getElementById('cmt'+id).value; if(!t) return; await fetch('/api/post/'+id+'/comment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})}); alert('💬 تم التعليق'); loadProfile();}
async function requestAccess(){let r=await fetch('/api/admin/request-access',{method:'POST'}); let j=await r.json(); alert(j.msg);}
async function approveAccess(){let code=document.getElementById('approveCode').value; let r=await fetch('/api/admin/approve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:code})}); let j=await r.json(); document.getElementById('approveMsg').innerText=j.msg||j.error; if(r.ok) loadAdminStats();}
async function loadBadgeAdmin(){let r=await fetch('/api/users'); let j=await r.json(); let h=''; j.forEach(u=>{h+=`<div class="item"><b>@${u.username}</b><button class="green" onclick="giveBadge(${u.id},'vip')">👑 اعطاء VIP</button><button onclick="giveBadge(${u.id},'verified')">✅ اعطاء توثيق</button><button class="orange" onclick="warnUser(${u.id})">⚠️ تحذير - سب (1/3)</button><button class="red" onclick="giveBadge(${u.id},'remove_vip')">❌ سحب VIP</button></div>`}); document.getElementById('adminBadgeUsers').innerHTML=h;}
async function giveBadge(id,badge){let r=await fetch('/api/admin/give-badge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:id,badge:badge})}); let j=await r.json(); alert(j.msg||j.error);}
async function warnUser(id){let reason=prompt('ليش تحذره؟ مثلا سب'); if(!reason) reason='سب'; let r=await fetch('/api/admin/warn',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:id,reason:reason})}); let j=await r.json(); alert(j.msg||j.error);}
async function loadAdminStats(){let r=await fetch('/api/admin/stats'); let j=await r.json(); if(j.error){document.getElementById('adminStats').innerText=j.error+' - لازم موافقة الملك فوق'; return;} document.getElementById('adminStats').innerHTML=`👥 كل المستخدمين: ${j.total_users} | 🆕 جدد اليوم: ${j.new_users_today} | 📝 منشورات اليوم: ${j.posts_today} | 💬 رسائل اليوم: ${j.messages_today} | 📸 ستوري اليوم: ${j.stories_today} | 📝 كل المنشورات: ${j.total_posts} | ⚠️ الخلل: ${j.last_error}`; let uh=''; j.users.forEach(u=>{uh+=`<div class="item"><b>@${u.username} ${u.is_king?'👑':''}</b><p>${u.bio||''}</p><button onclick="banUser(${u.id},1)">🚫 حظر يوم</button><button onclick="banUser(${u.id},2)">🚫 حظر يومين</button><button onclick="banUser(${u.id},3)">🚫 حظر 3 أيام</button><button class="red" onclick="banUser(${u.id},0)">🚫 حظر نهائي</button><button class="red" onclick="deleteUser(${u.id})">🗑️ حذف نهائي</button></div>`}); document.getElementById('adminUsers').innerHTML=uh; let ph=''; j.posts.forEach(p=>{ph+=`<div class="item"><b>${p.title} - @${p.username}</b><p>${p.content}</p><button class="red" onclick="deletePost(${p.id})">🗑️ حذف المنشور</button></div>`}); document.getElementById('adminPosts').innerHTML=ph||'ما فيه منشورات'; let bh=''; j.banned.forEach(b=>{bh+=`<div class="item"><b>@${b.username} - ${b.permanent?'نهائي':'حتى '+new Date(b.until*1000).toLocaleString()}</b><p>${b.reason}</p><button class="green" onclick="unbanUser(${b.user_id})">✅ فك حظر</button></div>`}); document.getElementById('adminBanned').innerHTML=bh||'ما فيه محظورين'; let ah=''; j.activity.forEach(a=>{ah+=`<div>🕐 ${new Date(a.created_at*1000).toLocaleString()} - @${a.username} - ${a.action}</div>`}); document.getElementById('adminActivity').innerHTML=ah||'ما فيه نشاط';}
async function banUser(id,days){let reason=prompt('ليش تحظره؟'); if(!reason) reason='مخالفة'; let r=await fetch('/api/admin/ban',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:id,days:days,reason:reason})}); let j=await r.json(); alert(j.msg||j.error); loadAdminStats();}
async function unbanUser(id){await fetch('/api/admin/unban/'+id,{method:'POST'}); alert('تم فك الحظر ✅'); loadAdminStats();}
async function deleteUser(id){if(!confirm('متأكد تحذف هذا الشخص نهائياً؟')) return; let r=await fetch('/api/admin/delete-user/'+id,{method:'POST'}); let j=await r.json(); alert(j.msg||j.error); loadAdminStats();}
async function deletePost(id){if(!confirm('تحذف هذا المنشور؟')) return; await fetch('/api/admin/delete-post/'+id,{method:'POST'}); alert('تم حذف المنشور ✅'); loadAdminStats();}
async function loadDiag(){let r=await fetch('/api/admin/diag-v17'); let j=await r.json(); if(j.error){document.getElementById('diagBox').innerText=j.error; return;} document.getElementById('diagBox').innerText=(j.msg||'')+' | قاعدة البيانات: '+(j.db_size||'')+' | الاخطاء: '+(j.errors||[]).join(' | ');}
async function cleanupImages(){let r=await fetch('/api/admin/cleanup',{method:'POST'}); let j=await r.json(); alert(j.msg||j.error);}
async function toggleMaintenance(){let r=await fetch('/api/admin/maintenance',{method:'POST'}); let j=await r.json(); if(j.error){alert(j.error); return;} document.getElementById('maintStatus').innerText = j.maintenance ? 'الموقع: قيد الصيانة 🚨' : 'الموقع: شغال ✅'; document.getElementById('maintenanceBanner').style.display = j.maintenance ? 'block' : 'none'; alert(j.maintenance?'تم ايقاف الموقع':'تم تشغيل الموقع ✅');}
async function checkMaint(){let r=await fetch('/api/maintenance'); let j=await r.json(); document.getElementById('maintenanceBanner').style.display = j.maintenance ? 'block' : 'none'; document.getElementById('maintStatus').innerText = j.maintenance ? 'الموقع: قيد الصيانة 🚨' : 'الموقع: شغال ✅';}
async function loadNotes(){let r=await fetch('/api/notes'); let j=await r.json(); let h=`<div onclick="openNotesModal()" style="min-width:70px;text-align:center;cursor:pointer"><div style="width:60px;height:60px;border-radius:50%;background:#f0f0f0;display:flex;align-items:center;justify-content:center;font-size:24px;margin:auto;border:2px dashed #ccc">+</div><p style="font-size:11px">ملاحظتي</p></div>`; j.forEach(n=>{let av=n.avatar&&n.avatar.startsWith('data:')?`<img src="${n.avatar}" style="width:60px;height:60px;border-radius:50%;object-fit:cover">`:`<div style="width:60px;height:60px;border-radius:50%;background:#eee;display:flex;align-items:center;justify-content:center;font-size:28px;margin:auto">${n.avatar||'👤'}</div>`; h+=`<div onclick="likeNote(${n.id})" style="min-width:80px;text-align:center;cursor:pointer">${av}<p style="font-size:11px">@${n.username}</p><div style="background:#f0f0f0;padding:6px;border-radius:15px;font-size:11px">${n.text}</div></div>`}); document.getElementById('notesBar').innerHTML=h;}
function openNotesModal(){document.getElementById('notesModal').style.display='flex';} function closeNotesModal(){document.getElementById('notesModal').style.display='none';}
async function saveNote(){let t=document.getElementById('noteInput').value; if(!t) return alert('اكتب ملاحظة'); let r=await fetch('/api/notes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})}); if(r.ok){alert('تم نشر الملاحظة ✅'); closeNotesModal(); loadNotes();} else alert('سجل دخول');}
async function likeNote(id){let r=await fetch('/api/notes/'+id+'/like',{method:'POST'}); if(r.ok) alert('❤️ تم التفاعل');}
async function loadChatListInstagram(){let r=await fetch('/api/chat-list'); let j=await r.json(); let h=''; j.forEach(u=>{let av=u.avatar&&u.avatar.startsWith('data:')?`<img src="${u.avatar}" style="width:50px;height:50px;border-radius:50%;object-fit:cover">`:`<div style="width:50px;height:50px;border-radius:50%;background:#eee;display:flex;align-items:center;justify-content:center;font-size:26px">${u.avatar||'👤'}</div>`; let dot=u.unread_count>0?`<span style="background:#00aaff;color:#fff;font-size:10px;padding:2px 6px;border-radius:10px">${u.unread_count}</span>`:''; h+=`<div onclick="openChatUser(${u.id})" style="display:flex;gap:12px;padding:12px;border-bottom:1px solid #f0f0f0;cursor:pointer">${av}<div style="flex:1"><b>@${u.username} ${u.is_king?'👑':''}</b><p style="font-size:13px;color:#666">${u.last_msg}</p></div><div><p style="font-size:11px;color:#888">${u.time_text}</p>${dot}</div></div>`}); document.getElementById('chatListInstagram').innerHTML=h||'ما فيه دردشات';}
function openChatUser(id){document.getElementById('chatUser').value=id; currentChat=id; loadChat();}
async function loadFeed(){let r=await fetch('/api/feed'); let j=await r.json(); document.getElementById('feed').innerHTML=j.map(p=>`<div class="card"><b>@${p.username}</b><h4>${p.title}</h4><p>${p.content||''}</p>${p.url&&p.url.startsWith('data:')?`<video src="${p.url}" controls style="width:100%"></video>`:''}<p>❤️ ${p.likes_count} | 👀 ${p.views}</p><button onclick="likePost(${p.id})">❤️ لايك</button><button onclick="viewPost(${p.id})">👀 مشاهدة</button></div>`).join('');}
setInterval(()=>{ if(document.getElementById('chatBox') && currentChat) loadChat(); }, 3000);
setInterval(checkMaint, 5000); setInterval(loadTopCreator, 30000); setInterval(loadNotes,30000); setInterval(loadChatListInstagram,10000);
loadMe();loadUsers();loadStoriesReal();loadKingFollowers();showSection('movies');checkMaint();loadTopCreator();loadChallenges();checkRewards();loadBadgeAdmin();
</script></body></html>
"""
LOGIN = """<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Amad World</title><style>body{font-family:sans-serif;background:#bfe8ff;padding:20px;text-align:center}.box{background:#fff;padding:20px;border-radius:20px;max-width:380px;margin:auto}input{padding:12px;width:90%;margin:8px;border-radius:12px}button{background:#00aaff;color:#fff;border:0;padding:12px 20px;border-radius:20px;width:95%;margin:5px}</style></head><body><div class="box"><h1>👑 Amad World</h1><input id="user" placeholder="@ اليوزر"><input id="pass" type="password" placeholder="كلمة السر"><button onclick="login()">دخول</button><hr><input id="newuser" placeholder="يوزر جديد 5 حروف"><input id="newpass" type="password" placeholder="كلمة سر"><button onclick="register()">حساب جديد</button><button onclick="window.location.href='/'">دخول كضيف</button></div><script>async function login(){let u=document.getElementById('user').value;let p=document.getElementById('pass').value;let r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u,password:p})});if(r.ok)window.location.href='/';else alert('غلط')}async function register(){let u=document.getElementById('newuser').value.toLowerCase();let p=document.getElementById('newpass').value;let r=await fetch('/api/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u,password:p})});if(r.ok)window.location.href='/';else alert('موجود')}</script></body></html>"""
@app.route("/")
def home():
    if SETTINGS["maintenance"]:
        return render_template_string(HOME + "<script>document.getElementById('maintenanceBanner').style.display='block';</script>")
    return render_template_string(HOME)
@app.route("/login")
def login_page(): return LOGIN
if __name__=="__main__":
    port=int(os.environ.get("PORT",5000)); app.run(host="0.0.0.0", port=port)
