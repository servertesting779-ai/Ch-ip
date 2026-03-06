#!/usr/bin/env python3
"""
DIABLO WINGO BOT — with Custom Menu Keyboard
Buttons appear at bottom of chat like image

Install: pip install python-telegram-bot
Run:     python3 telegram_bot.py
"""

import time, json, asyncio, urllib.request, random
from telegram import ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# ══════════════════════════════════════════════════════
#  CONFIG
# ══════════════════════════════════════════════════════
BOT_TOKEN = "8418860994:AAEdwdr_2igBNyTGncKrG5qnQ8RDR1WZ7YU"
WINGO_API = "https://draw.ar-lottery01.com/WinGo/WinGo_1M/GetHistoryIssuePage.json"
POLL_SECS = 8

# ══════════════════════════════════════════════════════
#  MENU KEYBOARD  (2×2 grid like the image)
# ══════════════════════════════════════════════════════
MENU_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton("▶️ START PREDICTION"),
            KeyboardButton("⏹ STOP PREDICTION"),
        ],
        [
            KeyboardButton("🎯 PREDICTION"),
            KeyboardButton("📊 ANALYSIS"),
        ],
        [
            KeyboardButton("📋 HISTORY"),
            KeyboardButton("🏆 STATS"),
        ],
    ],
    resize_keyboard=True,
)

# ══════════════════════════════════════════════════════
#  ALL 25 TASHAN PATTERN RULES  (A=SMALL  B=BIG)
# ══════════════════════════════════════════════════════
TASHAN_RULES = [
    {"id":  1, "pat": "ABABABABAB",         "name": "AB×5 Perfect Alternating",       "weight": 10},
    {"id":  2, "pat": "AABBAABB",           "name": "AABB×2 Double Repeat",            "weight": 9},
    {"id":  3, "pat": "AAABBBAAABBB",       "name": "AAABBB×2 Triple Repeat",          "weight": 9},
    {"id":  4, "pat": "AAAABBBBAAAABBBB",   "name": "AAAABBBB×2 Quad Repeat",          "weight": 10},
    {"id":  5, "pat": "AABAABAAB",          "name": "AAB×3 Two-Small-One-Big",         "weight": 8},
    {"id":  6, "pat": "AAAAAAABBBBBBBB",    "name": "7S-7B Mega Block",                "weight": 10},
    {"id":  7, "pat": "ABBABBABB",          "name": "ABB×3 One-Small-Two-Big",         "weight": 8},
    {"id":  8, "pat": "AAABAAABAAAB",       "name": "AAAB×3 Three-Small-One-Big",      "weight": 9},
    {"id":  9, "pat": "AAABBAAABB",         "name": "AAABB×2 Three-Two Repeat",        "weight": 9},
    {"id": 10, "pat": "AAAABBABBBAAA",      "name": "4-2-1-3-3 Mixed Block",           "weight": 7},
    {"id": 11, "pat": "ABBBABBBABBB",       "name": "ABBB×3 One-Three Repeat",         "weight": 9},
    {"id": 12, "pat": "ABABBABBB",          "name": "AB-ABB-ABBB Progressive Big",     "weight": 8},
    {"id": 13, "pat": "AABBAAABBBAAAABBBB", "name": "2-3-4 Escalating Blocks",         "weight": 10},
    {"id": 14, "pat": "ABBAAABBBBB",        "name": "1-2-3-4 Staircase",               "weight": 8},
    {"id": 15, "pat": "AAAABBBAAAB",        "name": "4-3-2-1 Descending",              "weight": 8},
    {"id": 16, "pat": "ABAABBAAABBB",       "name": "1-2-3 Block Progression",         "weight": 8},
    {"id": 17, "pat": "AABBBABBBAA",        "name": "2-3-1-3-2 Symmetric",             "weight": 7},
    {"id": 18, "pat": "ABBAAABBBBBBBBB",    "name": "1-2-3-8 Explosive Big",           "weight": 7},
    {"id": 19, "pat": "ABBBABBB",           "name": "ABBB×2 Short Repeat",             "weight": 8},
    {"id": 20, "pat": "AABBBAAABBB",        "name": "AABBB×2 Two-Three Repeat",        "weight": 8},
    {"id": 21, "pat": "ABAABAAAB",          "name": "AB-AAB-AAAB Progressive Small",   "weight": 8},
    {"id": 22, "pat": "AABAABBAABBB",       "name": "AAB-AABB-AABBB Triple Prog",      "weight": 8},
    {"id": 23, "pat": "AAABAAAB",           "name": "AAAB×2 Short Three-One",          "weight": 7},
    {"id": 24, "pat": "AAABBBAAAABBB",      "name": "AAABBB then AAAABBB",             "weight": 8},
    {"id": 25, "pat": "AAAABBBAAAABBB",     "name": "AAAABBB×2 Four-Three Repeat",     "weight": 9},
]

# ══════════════════════════════════════════════════════
#  STATE
# ══════════════════════════════════════════════════════
history          = []
last_results     = []
stats            = {"total": 0, "wins": 0}
last_sent_period = None
sent_results     = set()
subscribers      = set()
paused_subscribers = set()   # users who paused auto-predictions
_next_predict    = None
_next_period     = None
_next_conf       = 0
_active_rule     = None

# ══════════════════════════════════════════════════════
#  CORE ENGINE
# ══════════════════════════════════════════════════════
def sz(n):
    return "BIG" if int(n) >= 5 else "SMALL"

def to_ab(res, n=30):
    return "".join("A" if r["size"] == "SMALL" else "B" for r in res[:n])

def analyze_all_patterns(res):
    if len(res) < 5:
        return []
    ab = to_ab(res, 30)
    matches = []
    for rule in TASHAN_RULES:
        rp = rule["pat"]
        score = 0; match_type = None; matched_pat = ""
        if rp in ab:
            score = min(99, 75 + len(rp) * 1.5) * rule["weight"] / 10
            match_type = "FULL"; matched_pat = rp
        if not matched_pat:
            for slen in range(min(len(rp), len(ab)), 3, -1):
                if ab[:slen] == rp[:slen]:
                    score = (55 + slen * 4) * rule["weight"] / 10
                    match_type = "LIVE"; matched_pat = rp; break
        if not matched_pat:
            for ln in range(min(8, len(rp)), 3, -1):
                for i in range(len(rp) - ln + 1):
                    sub = rp[i:i+ln]
                    if sub in ab:
                        sc = (50 + ln * 5) * rule["weight"] / 10
                        if sc > score:
                            score = sc; match_type = "PARTIAL"; matched_pat = sub
                        break
                if matched_pat: break
        if matched_pat and score > 0:
            idx = ab.rfind(matched_pat)
            if idx >= 0:
                npos = (len(ab) - idx) % len(rp)
                next_char = rp[npos % len(rp)]
                next_pred = "SMALL" if next_char == "A" else "BIG"
            else:
                next_pred = None
            matches.append({
                "rule_id": rule["id"], "name": rule["name"],
                "score": round(score, 1), "match_type": match_type,
                "pattern": matched_pat, "next": next_pred,
            })
    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches

def weighted_vote(matches):
    votes = {"BIG": 0.0, "SMALL": 0.0}
    for m in matches[:10]:
        if m["next"]: votes[m["next"]] += m["score"]
    total = votes["BIG"] + votes["SMALL"]
    if total == 0: return None, 0, None
    winner = "BIG" if votes["BIG"] >= votes["SMALL"] else "SMALL"
    conf   = round((votes[winner] / total) * 100, 1)
    return winner, conf, matches[0] if matches else None

def stat_fallback(res):
    sizes = [r["size"] for r in res[:10]]
    if len(sizes) < 3: return random.choice(["BIG","SMALL"]), 60
    l3 = sizes[:3]
    if l3[0]==l3[1]==l3[2]: return ("SMALL" if l3[0]=="BIG" else "BIG"), 78
    if l3[0]!=l3[1] and l3[1]!=l3[2]: return ("SMALL" if l3[2]=="BIG" else "BIG"), 74
    big = sizes[:8].count("BIG"); sm = sizes[:8].count("SMALL")
    if big >= 6: return "SMALL", 70
    if sm  >= 6: return "BIG", 70
    return sizes[0], 62

def full_predict(res):
    matches = analyze_all_patterns(res)
    pred, conf, best_rule = weighted_vote(matches)
    if pred is None or conf < 55:
        fp, fc = stat_fallback(res)
        if pred is None or fc > conf:
            pred, conf = fp, fc; best_rule = None
    return pred, conf, best_rule, matches

def upd_stats():
    done = [h for h in history if h["result"] in ("WIN","LOSS")]
    stats["total"] = len(done)
    stats["wins"]  = sum(1 for h in done if h["result"] == "WIN")

def wr():
    if not stats["total"]: return "0%"
    return f"{stats['wins']/stats['total']*100:.1f}%"

def streak():
    s = 0
    for h in history:
        if h["result"] == "WIN": s += 1
        elif h["result"] == "LOSS": break
    return s

# ══════════════════════════════════════════════════════
#  MESSAGE BUILDERS
# ══════════════════════════════════════════════════════
def pred_msg(period, pred, conf, matches):
    dot = "🔴" if pred == "BIG" else "🔵"
    p   = period[-6:]
    lines = [
        f"╔══════════════════════════╗",
        f"║   🎯 *WINGO PREDICTION*   ║",
        f"╚══════════════════════════╝",
        f"",
        f"📌 *Period*   : `{p}`",
        f"{dot} *Predict*  : *{pred}*",
        f"📊 *Confidence*: `{conf:.0f}%`",
        f"",
    ]
    if matches:
        lines.append(f"🔍 *Top Pattern Matches:*")
        for m in matches[:3]:
            mt = {"FULL":"✅","LIVE":"🔆","PARTIAL":"🔸"}.get(m["match_type"],"•")
            ar = "🔴" if m["next"]=="BIG" else "🔵"
            lines.append(f"  {mt} Rule #{m['rule_id']} → {ar} {m['next']} `{m['score']:.0f}pts`")
    lines += [
        f"",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🏆 Rate: *{wr()}*  🔥 Streak: *{streak()}*",
        f"W:{stats['wins']}  L:{stats['total']-stats['wins']}  T:{stats['total']}",
    ]
    return "\n".join(lines)

def res_msg(period, pred, actual, result, conf):
    icon = "✅ WIN" if result=="WIN" else "❌ LOSS"
    pd = "🔴" if pred=="BIG" else "🔵"
    ad = "🔴" if actual=="BIG" else "🔵"
    p  = period[-6:]
    return "\n".join([
        f"{'✅' if result=='WIN' else '❌'} *RESULT* — Period `{p}`",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"{pd} Predicted : *{pred}*  `({conf:.0f}%)`",
        f"{ad} Actual    : *{actual}*",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"{'🎉' if result=='WIN' else '😔'} *{icon}*",
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🏆 Rate: *{wr()}*  🔥 Streak: *{streak()}*",
        f"W:{stats['wins']}  L:{stats['total']-stats['wins']}  T:{stats['total']}",
    ])

def hist_msg():
    done = [h for h in history if h["result"] in ("WIN","LOSS")][:12]
    if not done: return "⏳ No history yet. Wait for first prediction..."
    lines = ["📋 *RECENT RESULTS*\n",
             "`Period   Pred    Act`"]
    for h in done:
        ic = "✅" if h["result"]=="WIN" else "❌"
        lines.append(f"`{h['period'][-6:]}  {h['predict']:<7} {h['actual']:<5}`{ic}")
    lines.append(f"\n🏆 *Win Rate: {wr()}*  W:{stats['wins']} L:{stats['total']-stats['wins']}")
    return "\n".join(lines)

def analysis_msg(res):
    matches = analyze_all_patterns(res)
    if not matches: return "⏳ Not enough data yet. Please wait..."
    big_v = sum(m["score"] for m in matches if m["next"]=="BIG")
    sm_v  = sum(m["score"] for m in matches if m["next"]=="SMALL")
    tot   = big_v + sm_v
    lines = [
        "🔬 *PATTERN ANALYSIS*\n",
        f"📊 Analyzed last {min(30,len(res))} results",
        f"🎯 {len(matches)} patterns matched\n",
    ]
    if tot > 0:
        lines += [
            f"🔴 BIG   : `{big_v:.0f}pts` ({big_v/tot*100:.0f}%)",
            f"🔵 SMALL : `{sm_v:.0f}pts` ({sm_v/tot*100:.0f}%)",
            f"",
        ]
    lines.append(f"*Top 5 Rules:*")
    for m in matches[:5]:
        mt = {"FULL":"✅ FULL","LIVE":"🔆 LIVE","PARTIAL":"🔸 PART"}.get(m["match_type"],"•")
        ar = "🔴" if m["next"]=="BIG" else "🔵"
        lines.append(f"  Rule #{m['rule_id']} {mt} → {ar} *{m['next']}* `{m['score']:.0f}pts`")
        lines.append(f"  _{m['name']}_")
    return "\n".join(lines)

def stats_msg():
    return "\n".join([
        f"📊 *STATS*",
        f"━━━━━━━━━━━━━━━━━━━━",
        f"🏆 Win Rate : *{wr()}*",
        f"✅ Wins     : {stats['wins']}",
        f"❌ Losses   : {stats['total']-stats['wins']}",
        f"🎲 Total    : {stats['total']}",
        f"🔥 Streak   : {streak()}",
        f"📡 Engine   : 25 Tashan Rules",
    ])

# ══════════════════════════════════════════════════════
#  HANDLERS
# ══════════════════════════════════════════════════════
async def cmd_start(update, ctx: ContextTypes.DEFAULT_TYPE):
    cid = update.effective_chat.id
    subscribers.add(cid)
    paused_subscribers.discard(cid)
    await update.message.reply_text(
        "🤖 *DIABLO WINGO BOT v3*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅ *Subscribed!* Predictions auto-sent every minute.\n\n"
        "▶️ *START PREDICTION* — Enable auto predictions\n"
        "⏹ *STOP PREDICTION*  — Pause auto predictions\n\n"
        "👇 Use menu buttons below:",
        parse_mode="Markdown",
        reply_markup=MENU_KEYBOARD,
    )

async def cmd_stop(update, ctx: ContextTypes.DEFAULT_TYPE):
    subscribers.discard(update.effective_chat.id)
    paused_subscribers.discard(update.effective_chat.id)
    await update.message.reply_text("🛑 Unsubscribed. Send /start to re-subscribe.")

# Handle menu button taps
async def handle_menu(update, ctx: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    cid  = update.effective_chat.id
    subscribers.add(cid)

    if "START PREDICTION" in text:
        paused_subscribers.discard(cid)
        await update.message.reply_text(
            "▶️ *Auto-predictions ENABLED!*\n"
            "You will now receive predictions automatically every minute.",
            parse_mode="Markdown", reply_markup=MENU_KEYBOARD,
        )

    elif "STOP PREDICTION" in text:
        paused_subscribers.add(cid)
        await update.message.reply_text(
            "⏹ *Auto-predictions PAUSED.*\n"
            "Tap ▶️ *START PREDICTION* to resume, or tap 🎯 *PREDICTION* to get one manually.",
            parse_mode="Markdown", reply_markup=MENU_KEYBOARD,
        )

    elif "PREDICTION" in text:
        if _next_predict and _next_period:
            matches = analyze_all_patterns(last_results)
            await update.message.reply_text(
                pred_msg(_next_period, _next_predict, _next_conf, matches),
                parse_mode="Markdown", reply_markup=MENU_KEYBOARD,
            )
        else:
            await update.message.reply_text(
                "⏳ Collecting live data, please wait...",
                reply_markup=MENU_KEYBOARD,
            )

    elif "ANALYSIS" in text:
        await update.message.reply_text(
            analysis_msg(last_results),
            parse_mode="Markdown", reply_markup=MENU_KEYBOARD,
        )

    elif "HISTORY" in text:
        await update.message.reply_text(
            hist_msg(),
            parse_mode="Markdown", reply_markup=MENU_KEYBOARD,
        )

    elif "STATS" in text:
        await update.message.reply_text(
            stats_msg(),
            parse_mode="Markdown", reply_markup=MENU_KEYBOARD,
        )

# ══════════════════════════════════════════════════════
#  BROADCAST
# ══════════════════════════════════════════════════════
async def broadcast(bot, text):
    for cid in list(subscribers):
        if cid in paused_subscribers:
            continue   # skip users who paused predictions
        try:
            await bot.send_message(chat_id=cid, text=text,
                                   parse_mode="Markdown",
                                   reply_markup=MENU_KEYBOARD)
        except Exception:
            pass

# ══════════════════════════════════════════════════════
#  POLL LOOP
# ══════════════════════════════════════════════════════
async def poll_loop(bot):
    global last_sent_period, _next_predict, _next_period, _next_conf, _active_rule
    print("🚀 DIABLO WINGO BOT running — 25 Tashan patterns loaded")

    while True:
        try:
            url = f"{WINGO_API}?t={int(time.time()*1000)}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                items = json.loads(r.read().decode()).get("data",{}).get("list",[])

            if not items:
                await asyncio.sleep(POLL_SECS); continue

            new_res = [{"number": int(i["number"]), "size": sz(i["number"])} for i in items[:15]]
            last_results[:] = (new_res + last_results)[:40]

            for item in items:
                issue  = item["issueNumber"]
                actual = sz(item["number"])
                for entry in history:
                    if entry["period"]==issue and entry["actual"]=="?" and issue not in sent_results:
                        entry["actual"] = actual
                        entry["result"] = "WIN" if entry["predict"]==actual else "LOSS"
                        upd_stats()
                        await broadcast(bot, res_msg(issue, entry["predict"], actual,
                                                     entry["result"], entry.get("conf",0)))
                        sent_results.add(issue)
                        print(f"[RESULT]  {issue[-6:]} → {actual} → {entry['result']}")

            nxt = str(int(items[0]["issueNumber"]) + 1)
            _next_period = nxt

            if nxt != last_sent_period:
                pred, conf, best_rule, matches = full_predict(last_results)
                _next_predict = pred; _next_conf = conf; _active_rule = best_rule

                if not any(h["period"]==nxt for h in history):
                    history.insert(0, {"period":nxt,"predict":pred,
                                       "actual":"?","result":"WAIT","conf":conf})
                    history[:] = history[:60]

                await broadcast(bot, pred_msg(nxt, pred, conf, matches))
                last_sent_period = nxt
                rule_name = best_rule["name"] if best_rule else "Stat Fallback"
                print(f"[PREDICT] {nxt[-6:]} → {pred}  conf={conf:.0f}%  rule={rule_name}")

        except Exception as e:
            print(f"[ERROR] {e}")

        await asyncio.sleep(POLL_SECS)

# ══════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════
async def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("stop",  cmd_stop))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, handle_menu
    ))
    async with app:
        await app.start()
        await app.updater.start_polling()
        await poll_loop(app.bot)

if __name__ == "__main__":
    asyncio.run(main())
