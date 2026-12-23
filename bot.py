import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID_RAW = os.getenv("ADMIN_ID", "0")
ADMIN_ID = int(ADMIN_ID_RAW) if ADMIN_ID_RAW.isdigit() else 0
PHONE_NUMBER = "+998 93 109 71 15"

# Menyu (siz yuborgan tartibda, ikkala Katta burger alohida)
MENU = [
    ("Pepperoni pitsa (40 sm)", 55000),
    ("Go‘shtli pitsa (40 sm)", 60000),
    ("Qazili va go‘shtli pitsa", 65000),
    ("Assorti pitsa", 65000),
    ("Tovuqli lavash", 25000),
    ("Go‘shtli lavash mini", 30000),
    ("Go‘shtli lavash katta", 35000),
    ("Pishloqli lavash", 38000),
    ("Klassik burger", 33000),
    ("Katta burger", 40000),
    ("Katta burger", 40000),
    ("Sirli burger kichik", 35000),
    ("Sirli burger katta", 43000),
    ("Hot-dog", 12000),
    ("Katta hot-dog", 15000),
    ("Kanada sosiska", 18000),
    ("Qazili hot-dog", 35000),
    ("Klassik fri", 15000),
    ("Klab sendvich", 35000),
    ("Strips", 30000),
    ("Kapuchino", 6000),
    ("MacCoffee", 5000),
    ("Qora kofe", 3000),
]


class OrderState(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    waiting_address = State()
    waiting_payment = State()


router = Router()
# Oddiy xotira: {user_id: {item_idx: qty}}
carts: dict[int, dict[int, int]] = {}


def format_price(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " so‘m"


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🍕 Menyu"), KeyboardButton(text="🛒 Savat")],
            [KeyboardButton(text="🛵 Dastavka"), KeyboardButton(text="📢 Aksiyalar")],
            [KeyboardButton(text="📞 Aloqa")],
        ],
        resize_keyboard=True,
    )


def menu_inline_kb() -> InlineKeyboardMarkup:
    rows = []
    for idx, (name, price) in enumerate(MENU):
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"➕ {name} — {format_price(price)}",
                    callback_data=f"add:{idx}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="🛒 Savatni ko‘rish", callback_data="view_cart")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_cart_summary(user_id: int) -> tuple[str, int]:
    user_cart = carts.get(user_id, {})
    if not user_cart:
        return "🛒 Savatingiz hozircha bo‘sh.", 0
    lines = ["🛒 <b>Sizning savatingiz:</b>\n"]
    total = 0
    for idx, qty in user_cart.items():
        if qty > 0 and 0 <= idx < len(MENU):
            name, price = MENU[idx]
            subtotal = price * qty
            total += subtotal
            lines.append(f"• {name} x{qty} = <b>{format_price(subtotal)}</b>")
    lines.append(f"\n💰 <b>Jami:</b> {format_price(total)}")
    return "\n".join(lines), total


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🍕 <b>MUXRIDDIN PITSA MARKAZI</b>\n"
        "Xush kelibsiz! Mazali pitsa, burger, lavash va boshqa taomlar sizni kutmoqda.",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )


@router.message(F.text == "🍕 Menyu")
async def show_menu(message: Message):
    await message.answer(
        "📋 <b>Menyu</b> — kerakli taomni bosib savatga qo‘shing:",
        reply_markup=menu_inline_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("add:"))
async def add_item(callback: CallbackQuery):
    idx = int(callback.data.split(":")[1])
    uid = callback.from_user.id
    carts.setdefault(uid, {})
    carts[uid][idx] = carts[uid].get(idx, 0) + 1
    name, _ = MENU[idx]
    await callback.answer(f"{name} savatga qo‘shildi ({carts[uid][idx]} ta)", show_alert=False)


@router.callback_query(F.data == "view_cart")
@router.message(F.text == "🛒 Savat")
async def show_cart(event: Message | CallbackQuery):
    uid = event.from_user.id
    text, total = get_cart_summary(uid)
    kb = None
    if total > 0:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🛵 Buyurtma berish", callback_data="checkout")],
                [InlineKeyboardButton(text="🗑 Savatni tozalash", callback_data="clear_cart")],
            ]
        )
    if isinstance(event, CallbackQuery):
        await event.message.answer(text, reply_markup=kb, parse_mode="HTML")
        await event.answer()
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "clear_cart")
async def clear_cart(callback: CallbackQuery):
    carts.pop(callback.from_user.id, None)
    await callback.message.edit_text("🗑 Savat tozalandi.")
    await callback.answer()


@router.message(F.text == "🛵 Dastavka")
@router.callback_query(F.data == "checkout")
async def start_checkout(event: Message | CallbackQuery, state: FSMContext):
    uid = event.from_user.id
    _, total = get_cart_summary(uid)
    target = event.message if isinstance(event, CallbackQuery) else event
    if total == 0:
        await target.answer(
            "Avval menyudan taom tanlab savatga qo‘shing.",
            reply_markup=main_menu_kb(),
        )
        if isinstance(event, CallbackQuery):
            await event.answer()
        return

    await state.set_state(OrderState.waiting_name)
    await target.answer(
        "Ismingizni kiriting:",
        reply_markup=ReplyKeyboardRemove(),
    )
    if isinstance(event, CallbackQuery):
        await event.answer()


@router.message(OrderState.waiting_name)
async def get_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(OrderState.waiting_phone)
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer("Telefon raqamingizni yuboring yoki yozing:", reply_markup=kb)


@router.message(OrderState.waiting_phone)
async def get_phone(message: Message, state: FSMContext):
    phone = message.contact.phone_number if message.contact else message.text.strip()
    await state.update_data(phone=phone)
    await state.set_state(OrderState.waiting_address)
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📍 Geolokatsiyani yuborish", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer(
        "Yetkazib berish manzilini yozing yoki geolokatsiya yuboring:",
        reply_markup=kb,
    )


@router.message(OrderState.waiting_address)
async def get_address(message: Message, state: FSMContext):
    if message.location:
        addr = f"Geolokatsiya: {message.location.latitude}, {message.location.longitude}"
    else:
        addr = message.text.strip()
    await state.update_data(address=addr)
    await state.set_state(OrderState.waiting_payment)
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💵 Naqd"), KeyboardButton(text="💳 Karta")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer("To‘lov turini tanlang:", reply_markup=kb)


@router.message(OrderState.waiting_payment)
async def finish_order(message: Message, state: FSMContext, bot: Bot):
    payment = message.text.strip()
    data = await state.get_data()
    uid = message.from_user.id
    cart_text, total = get_cart_summary(uid)

    order_summary = (
        "🆕 <b>YANGI BUYURTMA — MUXRIDDIN PITSA MARKAZI</b>\n\n"
        f"👤 <b>Mijoz:</b> {data.get('name')}\n"
        f"📞 <b>Tel:</b> {data.get('phone')}\n"
        f"📍 <b>Manzil:</b> {data.get('address')}\n"
        f"💳 <b>To‘lov:</b> {payment}\n\n"
        f"{cart_text}"
    )

    if ADMIN_ID:
        try:
            await bot.send_message(ADMIN_ID, order_summary, parse_mode="HTML")
        except Exception as e:
            logging.error(f"Adminga yuborishda xato: {e}")

    carts.pop(uid, None)
    await state.clear()
    await message.answer(
        "✅ Buyurtmangiz qabul qilindi! Tez orada operator yoki kuryer bog‘lanadi.",
        reply_markup=main_menu_kb(),
    )


@router.message(F.text == "📢 Aksiyalar")
async def show_promos(message: Message):
    await message.answer(
        "📢 <b>Aksiyalar va yangiliklar:</b>\n"
        "Yangi aksiyalar va maxsus takliflar haqida bot orqali xabar beramiz.",
        parse_mode="HTML",
    )


@router.message(F.text == "📞 Aloqa")
async def show_contact(message: Message):
    await message.answer(
        f"🍕 <b>MUXRIDDIN PITSA MARKAZI</b>\n"
        f"📞 Aloqa raqami: <b>{PHONE_NUMBER}</b>\n"
        f"🛵 Dastavka xizmati mavjud.",
        parse_mode="HTML",
    )


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN muhit o‘zgaruvchisi topilmadi.")
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
