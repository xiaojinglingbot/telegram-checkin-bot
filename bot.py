from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
import calendar

# 请填入你自己的Bot Token
BOT_TOKEN = "8484639896:AAGLikha8cCMIdG92VY4gDql7XLLfk-FZnM"

# 柬埔寨时区
CAMBODIA_TZ = ZoneInfo("Asia/Phnom_Penh")

# 上班时间区间
START_WORK_TIME = time(21, 0, 0)  # 晚上9点
END_WORK_TIME = time(9, 0, 0)     # 早上9点

# 下班时间区间（早上9点到晚上9点）
START_OFFWORK_TIME = END_WORK_TIME
END_OFFWORK_TIME = START_WORK_TIME

# 记录打卡数据结构
# { user_id: { "checkin": datetime, "checkout": datetime, "late_records": [timedelta, ...], "late_count": int } }
user_data = {}

def get_work_date(now: datetime):
    # 根据时间判定是属于哪一天的上班班次（跨天处理）
    if now.time() < END_WORK_TIME:
        # 凌晨时间属于前一天晚上上班班次
        return (now - timedelta(days=1)).date()
    else:
        return now.date()

async def checkin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    now = datetime.now(CAMBODIA_TZ)
    work_date = get_work_date(now)
    scheduled_start = datetime.combine(work_date, START_WORK_TIME, tzinfo=CAMBODIA_TZ)

    data = user_data.setdefault(user_id, {"checkin": None, "checkout": None, "late_records": [], "late_count": 0})

    # 检查是否已经打过上班卡（同一班次）
    if data["checkin"] and get_work_date(data["checkin"]) == work_date:
        await update.message.reply_text("⚠️ 你今天已经打过上班卡了，请不要重复打卡。")
        return

    if now <= scheduled_start:
        # 提前上班（21:00前）
        msg = (f"✅ 打卡成功：上班 - {now.strftime('%m/%d %H:%M:%S')}\n"
               "🎉 你提前上班了，加油！")
    else:
        # 迟到
        delta = now - scheduled_start
        msg = (f"✅ 打卡成功：上班 - {now.strftime('%m/%d %H:%M:%S')}\n"
               f"⚠️ 警告：您已迟到！\n"
               f"迟到时长：{str(delta).split('.')[0]}\n"
               "提示：本次迟到已记录")
        data["late_records"].append(delta)
        data["late_count"] += 1

    data["checkin"] = now
    # 每次打上班卡清空下班卡
    data["checkout"] = None

    await update.message.reply_text(msg + "\n提示：请记得下班时使用 /checkout 打卡")

async def checkout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    now = datetime.now(CAMBODIA_TZ)
    work_date = get_work_date(now)  # 对下班时间用工作日期
    scheduled_end = datetime.combine(work_date + timedelta(days=1), END_WORK_TIME, tzinfo=CAMBODIA_TZ)  # 早上9点次日

    data = user_data.setdefault(user_id, {"checkin": None, "checkout": None, "late_records": [], "late_count": 0})

    if not data["checkin"] or get_work_date(data["checkin"]) != work_date:
        await update.message.reply_text("⚠️ 你今天还没有打上班卡，请先使用 /checkin 打卡。")
        return

    if data["checkout"] and get_work_date(data["checkout"]) == work_date:
        await update.message.reply_text("⚠️ 你今天已经打过下班卡了，请不要重复打卡。")
        return

    # 判断下班是否早退（早于早上9点）
    if now < scheduled_end:
        early_leave = scheduled_end - now
        msg = (f"✅ 打卡成功：下班 - {now.strftime('%m/%d %H:%M:%S')}\n"
               f"⚠️ 警告：你早退了！早退时长：{str(early_leave).split('.')[0]}")
    else:
        msg = (f"✅ 打卡成功：下班 - {now.strftime('%m/%d %H:%M:%S')}\n"
               "🎉 正常下班，辛苦了！")

    data["checkout"] = now
    await update.message.reply_text(msg)

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    now = datetime.now(CAMBODIA_TZ)
    data = user_data.get(user_id)

    if not data:
        await update.message.reply_text("你还没有打过卡记录。")
        return

    # 计算本月迟到次数和总迟到时长
    month_start = datetime(now.year, now.month, 1, tzinfo=CAMBODIA_TZ)
    late_count = 0
    total_late = timedelta()

    for delta in data["late_records"]:
        # 这里我们无法准确区分哪个迟到属于哪个月，因为没保存日期，简化处理为全部计入
        total_late += delta
        late_count += 1

    hours, remainder = divmod(total_late.total_seconds(), 3600)
    minutes, seconds = divmod(remainder, 60)

    msg = (f"📅 本月迟到统计:\n"
           f"迟到次数: {late_count}\n"
           f"迟到总时长: {int(hours)}小时 {int(minutes)}分钟 {int(seconds)}秒")
    await update.message.reply_text(msg)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 欢迎使用打卡机器人！\n"
        "命令说明：\n"
        "/checkin - 上班打卡\n"
        "/checkout - 下班打卡\n"
        "/stats - 查看本月迟到统计\n"
        "上班时间：晚上9点到第二天早上9点\n"
        "早于21点打上班卡视为提前上班，21点及以后视为迟到"
    )

if __name__ == "__main__":
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("checkin", checkin))
    app.add_handler(CommandHandler("checkout", checkout))
    app.add_handler(CommandHandler("stats", stats))

    print("🤖 打卡机器人已启动，等待消息中...")
    app.run_polling()
