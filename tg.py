import sqlite3
import random
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from flask import Flask
import threading
import os

TOKEN = "8265192837:AAFjO4TNxGDArDiD1_cF4Y0W3W8UDKdm4XM"
ADMIN_IDS = [7687078555]

# ============ FLASK FOR RENDER ============
flask_app = Flask(__name__)

@flask_app.route('/')
def home():
    return "🤖 Bot is running!"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    flask_app.run(host="0.0.0.0", port=port)

# ============ DATABASE ============
def init_db():
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (user_id INTEGER PRIMARY KEY, name TEXT, balance INTEGER, points INTEGER, won INTEGER, total INTEGER, photo TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS matches 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, team1 TEXT, team2 TEXT, date TEXT, status TEXT, locked INTEGER DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS bets 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, match_id INTEGER, team TEXT, amount INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS daily 
                 (user_id INTEGER, last_claim TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS spin 
                 (user_id INTEGER PRIMARY KEY, last_claim TEXT)''')
    conn.commit()
    conn.close()

init_db()

def get_user(user_id, name=""):
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = c.fetchone()
    if not user:
        c.execute("INSERT INTO users (user_id, name, balance, points, won, total) VALUES (?, ?, 1000, 0, 0, 0)", (user_id, name))
        conn.commit()
        user = (user_id, name, 1000, 0, 0, 0, None)
    conn.close()
    return user

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    name = user.first_name
    get_user(user.id, name)
    await update.message.reply_text(f'🏏 CRICKET FANTASY LEAGUE\n\nWelcome {name}! 👋\n💰 1000 credits | 🏆 0 pts\n\n📌 /daily | /matches | /profile | /leaderboard')

async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    data = get_user(user.id)
    name = user.first_name
    if data[6]:
        await update.message.reply_photo(photo=data[6], caption=f'👤 PROFILE\n\n{name} | ID: {user.id}\n💰 {data[2]} | 🏆 {data[3]} | 📊 {data[4]}/{data[5]}\n\n🔄 /setpfp | ❌ /rmpfp')
    else:
        await update.message.reply_text(f'👤 PROFILE\n\n{name} | ID: {user.id}\n💰 {data[2]} | 🏆 {data[3]} | 📊 {data[4]}/{data[5]}\n\n🔄 /setpfp | ❌ /rmpfp')

async def setpfp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message or not update.message.reply_to_message.photo:
        await update.message.reply_text('❌ Reply to a photo with /setpfp')
        return
    photo = update.message.reply_to_message.photo[-1].file_id
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("UPDATE users SET photo=? WHERE user_id=?", (photo, update.effective_user.id))
    conn.commit()
    conn.close()
    await update.message.reply_text('✅ Profile photo updated!\n/profile to view')

async def rmpfp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("UPDATE users SET photo=NULL WHERE user_id=?", (update.effective_user.id,))
    conn.commit()
    conn.close()
    await update.message.reply_text('❌ Profile photo removed!\n/profile to view')

async def daily(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT last_claim FROM daily WHERE user_id=?", (user_id,))
    row = c.fetchone()
    now = datetime.now()
    if row and row[0]:
        last = datetime.fromisoformat(row[0])
        diff = now - last
        if diff < timedelta(hours=24):
            remaining = 24 - diff.seconds // 3600
            rem_min = (24 * 3600 - diff.seconds) // 60
            await update.message.reply_text(f'⚠️ Already claimed today!\n⏰ Come back in {remaining}h {rem_min%60}m')
            conn.close()
            return
    c.execute("INSERT OR REPLACE INTO daily VALUES (?, ?)", (user_id, now.isoformat()))
    c.execute("UPDATE users SET balance = balance + 500 WHERE user_id=?", (user_id,))
    conn.commit()
    c.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    new_bal = c.fetchone()[0]
    conn.close()
    await update.message.reply_text(f'🎁 DAILY REWARD\n✅ +500 credits\n\nBefore: {new_bal-500} → After: {new_bal} 💰\n⏰ Next: 24h')

async def spin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS spin (user_id INTEGER PRIMARY KEY, last_claim TEXT)")
    c.execute("SELECT last_claim FROM spin WHERE user_id=?", (user_id,))
    row = c.fetchone()
    now = datetime.now()
    if row and row[0]:
        last = datetime.fromisoformat(row[0])
        diff = now - last
        if diff < timedelta(hours=24):
            remaining = 24 - diff.seconds // 3600
            rem_min = (24 * 3600 - diff.seconds) // 60
            await update.message.reply_text(f'⏰ Already spin today!\nCome back after {remaining}h {rem_min%60}m')
            conn.close()
            return
    amount = random.randint(1000, 10000)
    c.execute("INSERT OR REPLACE INTO spin (user_id, last_claim) VALUES (?, ?)", (user_id, now.isoformat()))
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, user_id))
    c.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    new_bal = c.fetchone()[0]
    conn.commit()
    conn.close()
    if amount == 10000:
        await update.message.reply_text(f'🎡 DAILY SPIN\n\n🎉 JACKPOT! 10000 💰\n\nBalance: {new_bal-amount} → {new_bal} 💰\n⏰ Next: 24h')
    else:
        await update.message.reply_text(f'🎡 DAILY SPIN\n\nYou got {amount} 💰\n\nBalance: {new_bal-amount} → {new_bal} 💰\n⏰ Next: 24h')

async def matches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT id, team1, team2, date, locked FROM matches WHERE locked=0")
    matches = c.fetchall()
    if not matches:
        await update.message.reply_text('📭 No active matches')
        conn.close()
        return
    msg = "🏏 IPL MATCHES\n\n"
    for m in matches:
        status = "🔓 OPEN" if m[4] == 0 else "🔒 LOCKED"
        msg += f'📍 {m[1]} vs {m[2]}\n📅 {m[3]} | {status}\n/betmatch {m[1]} <amount> | /betmatch {m[2]} <amount>\n\n'
    user = get_user(update.effective_user.id)
    msg += f'💰 Your balance: {user[2]} 💰'
    await update.message.reply_text(msg)
    conn.close()

async def betmatch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if len(args) < 2:
        await update.message.reply_text('❌ Usage: /betmatch TEAM AMOUNT\n\nExample: /betmatch KKR 1000')
        return
    team = args[0].upper()
    try:
        amount = int(args[1])
    except:
        await update.message.reply_text('❌ Amount must be a number!')
        return
    if amount < 100:
        await update.message.reply_text('❌ Minimum bet is 100 credits!')
        return
    user = get_user(update.effective_user.id)
    if user[2] < amount:
        await update.message.reply_text(f'❌ Insufficient credits!\n\nNeed: {amount} 💰\nHave: {user[2]} 💰\n\n/daily for +500 credits')
        return
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT id, team1, team2, locked FROM matches WHERE (team1=? OR team2=?) AND locked=0", (team, team))
    match = c.fetchone()
    if not match:
        await update.message.reply_text(f'❌ Match with team {team} not found!\n\n/matches to see active matches')
        conn.close()
        return
    if match[3] == 1:
        await update.message.reply_text(f'🔒 Betting closed for {match[1]} vs {match[2]}!')
        conn.close()
        return
    c.execute("INSERT INTO bets (user_id, match_id, team, amount) VALUES (?, ?, ?, ?)", (update.effective_user.id, match[0], team, amount))
    c.execute("UPDATE users SET balance = balance - ?, total = total + 1 WHERE user_id=?", (amount, update.effective_user.id))
    conn.commit()
    conn.close()
    await update.message.reply_text(f'✅ BET PLACED!\n\n🏏 Match: {match[1]} vs {match[2]}\n🎯 Team: {team}\n💰 Amount: {amount} 💰\n\n📊 Your balance: {user[2]-amount} 💰')

async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT name, balance FROM users ORDER BY balance DESC LIMIT 10")
    users = c.fetchall()
    msg = "🏆 TOP 10 RICHEST USERS\n\n"
    for i, u in enumerate(users, 1):
        medal = "👑" if i==1 else "🥈" if i==2 else "🥉" if i==3 else f"{i}."
        msg += f"{medal} {u[0]} - {u[1]} 💰\n"
    user = get_user(update.effective_user.id)
    rank = c.execute("SELECT COUNT(*) FROM users WHERE balance > ?", (user[2],)).fetchone()[0] + 1
    msg += f"\n📊 Your rank: #{rank} | Balance: {user[2]} 💰"
    await update.message.reply_text(msg)
    conn.close()

async def allbets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT id, team1, team2 FROM matches WHERE locked=0")
    matches = c.fetchall()
    if not matches:
        await update.message.reply_text('📭 No active bets')
        conn.close()
        return
    full_msg = "📊 ALL ACTIVE BETS\n\n"
    for match in matches:
        c.execute("SELECT b.team, b.amount, u.name FROM bets b JOIN users u ON b.user_id=u.user_id WHERE b.match_id=?", (match[0],))
        bets = c.fetchall()
        if not bets:
            continue
        team1_amount = 0
        team2_amount = 0
        team1_users = []
        team2_users = []
        for bet in bets:
            if bet[0] == match[1]:
                team1_amount += bet[1]
                team1_users.append(f"{bet[2]} - {bet[1]}")
            else:
                team2_amount += bet[1]
                team2_users.append(f"{bet[2]} - {bet[1]}")
        full_msg += f'🏏 {match[1]} vs {match[2]}\n━━━━━━━━━━━━━━━━━━━━━━\n🎯 {match[1]} (Total: {team1_amount} 💰)\n'
        for i, u in enumerate(team1_users, 1):
            full_msg += f'   {i}. {u}\n'
        full_msg += f'\n🎯 {match[2]} (Total: {team2_amount} 💰)\n'
        for i, u in enumerate(team2_users, 1):
            full_msg += f'   {i}. {u}\n'
        full_msg += f'\n💣 Total Pool: {team1_amount + team2_amount} 💰\n\n'
    await update.message.reply_text(full_msg)
    conn.close()

# ============ ADMIN COMMANDS ============
async def addmatch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('❌ Admin only!')
        return
    args = context.args
    if len(args) < 4:
        await update.message.reply_text('❌ Usage: /addmatch TEAM1 vs TEAM2 YYYY-MM-DD')
        return
    team1 = args[0]
    team2 = args[2]
    date = args[3]
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("INSERT INTO matches (team1, team2, date, status, locked) VALUES (?, ?, ?, 'upcoming', 0)", (team1, team2, date))
    conn.commit()
    conn.close()
    await update.message.reply_text(f'✅ MATCH ADDED!\n\n🏏 {team1} vs {team2}\n📅 {date}')

async def lockmatch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('❌ Admin only!')
        return
    args = context.args
    if len(args) < 3:
        await update.message.reply_text('❌ Usage: /lockmatch TEAM1 vs TEAM2')
        return
    team1 = args[0]
    team2 = args[2]
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("UPDATE matches SET locked=1 WHERE team1=? AND team2=?", (team1, team2))
    c.execute("SELECT COUNT(*) FROM bets b JOIN matches m ON b.match_id=m.id WHERE m.team1=? AND m.team2=?", (team1, team2))
    count = c.fetchone()[0]
    c.execute("SELECT SUM(amount) FROM bets b JOIN matches m ON b.match_id=m.id WHERE m.team1=? AND m.team2=?", (team1, team2))
    total = c.fetchone()[0] or 0
    conn.commit()
    conn.close()
    await update.message.reply_text(f'🔒 MATCH LOCKED!\n\n🏏 {team1} vs {team2}\n📊 Bets: {count}\n💰 Pool: {total} 💰\n\n❌ No more bets!')

async def result(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('❌ Admin only!')
        return
    args = context.args
    if len(args) < 4:
        await update.message.reply_text('❌ Usage: /result TEAM1 vs TEAM2 WINNER')
        return
    team1 = args[0]
    team2 = args[2]
    winner = args[3].upper()
    if winner not in [team1.upper(), team2.upper()]:
        await update.message.reply_text(f'❌ Winner must be {team1} or {team2}!')
        return
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT id, locked FROM matches WHERE team1=? AND team2=?", (team1, team2))
    match = c.fetchone()
    if not match:
        await update.message.reply_text('❌ Match not found!')
        conn.close()
        return
    if match[1] == 0:
        await update.message.reply_text('❌ Use /lockmatch first!')
        conn.close()
        return
    c.execute("SELECT user_id, amount FROM bets WHERE match_id=?", (match[0],))
    bets = c.fetchall()
    winners = 0
    losers = 0
    total_paid = 0
    for bet in bets:
        c.execute("SELECT balance, won, points FROM users WHERE user_id=?", (bet[0],))
        u = c.fetchone()
        c.execute("SELECT team FROM bets WHERE user_id=? AND match_id=?", (bet[0], match[0]))
        bet_team = c.fetchone()[0]
        if bet_team.upper() == winner:
            win_amount = bet[1] * 2
            c.execute("UPDATE users SET balance = ?, won = ?, points = points + 10 WHERE user_id=?", (u[0] + win_amount, u[1] + 1, bet[0]))
            total_paid += win_amount
            winners += 1
        else:
            c.execute("UPDATE users SET points = points - 5 WHERE user_id=?", (bet[0],))
            losers += 1
    c.execute("DELETE FROM bets WHERE match_id=?", (match[0],))
    c.execute("DELETE FROM matches WHERE id=?", (match[0],))
    conn.commit()
    conn.close()
    await update.message.reply_text(f'📢 MATCH RESULT!\n\n🏏 {team1} vs {team2}\n🏆 Winner: {winner}\n\n✅ Winners: {winners} (+10 pts)\n❌ Losers: {losers} (-5 pts)\n💰 Payout: {total_paid} 💰')

async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('❌ Admin only!')
        return
    args = context.args
    if len(args) < 1 or not update.message.reply_to_message:
        await update.message.reply_text('❌ Reply to user with /add AMOUNT')
        return
    try:
        amount = int(args[0])
    except:
        await update.message.reply_text('❌ Amount must be a number!')
        return
    target = update.message.reply_to_message.from_user
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT balance, name FROM users WHERE user_id=?", (target.id,))
    old = c.fetchone()
    if not old:
        await update.message.reply_text('❌ User not found!')
        conn.close()
        return
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, target.id))
    conn.commit()
    conn.close()
    await update.message.reply_text(f'✅ ADDED {amount} to {old[1]}\nBalance: {old[0]} → {old[0]+amount} 💰')

async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('❌ Admin only!')
        return
    args = context.args
    if len(args) < 1 or not update.message.reply_to_message:
        await update.message.reply_text('❌ Reply to user with /remove AMOUNT')
        return
    try:
        amount = int(args[0])
    except:
        await update.message.reply_text('❌ Amount must be a number!')
        return
    target = update.message.reply_to_message.from_user
    conn = sqlite3.connect('fantasy.db')
    c = conn.cursor()
    c.execute("SELECT balance, name FROM users WHERE user_id=?", (target.id,))
    old = c.fetchone()
    if not old:
        await update.message.reply_text('❌ User not found!')
        conn.close()
        return
    if old[0] < amount:
        await update.message.reply_text(f'❌ Insufficient! Balance: {old[0]} 💰')
        conn.close()
        return
    c.execute("UPDATE users SET balance = balance - ? WHERE user_id=?", (amount, target.id))
    conn.commit()
    conn.close()
    await update.message.reply_text(f'❌ REMOVED {amount} from {old[1]}\nBalance: {old[0]} → {old[0]-amount} 💰')

# ============ MAIN ============
def main():
    # Start Flask in background
    flask_thread = threading.Thread(target=run_flask)
    flask_thread.start()
    
    # Start Bot
    bot_app = Application.builder().token(TOKEN).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(CommandHandler("profile", profile))
    bot_app.add_handler(CommandHandler("setpfp", setpfp))
    bot_app.add_handler(CommandHandler("rmpfp", rmpfp))
    bot_app.add_handler(CommandHandler("daily", daily))
    bot_app.add_handler(CommandHandler("spin", spin))
    bot_app.add_handler(CommandHandler("matches", matches))
    bot_app.add_handler(CommandHandler("betmatch", betmatch))
    bot_app.add_handler(CommandHandler("leaderboard", leaderboard))
    bot_app.add_handler(CommandHandler("allbets", allbets))
    bot_app.add_handler(CommandHandler("addmatch", addmatch))
    bot_app.add_handler(CommandHandler("lockmatch", lockmatch))
    bot_app.add_handler(CommandHandler("result", result))
    bot_app.add_handler(CommandHandler("add", add))
    bot_app.add_handler(CommandHandler("remove", remove))
    
    print("🤖 Bot is running on Render...")
    bot_app.run_polling()

if __name__ == "__main__":
    main()
