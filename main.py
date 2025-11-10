from highrise import BaseBot, User, Position, AnchorPosition
from highrise.models import SessionMetadata
import random
import asyncio
import re
from typing import Dict, List, Set, Optional
from datetime import datetime, timedelta
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


EMOTES = [
    "emote-hello", "emote-wave", "emote-tired", "emote-bow", "emote-clap",
    "emote-shy", "emote-sad", "emote-no", "emote-yes", "emote-laugh",
    "emote-confused", "emote-peace", "emote-angry", "emote-charging", "emote-panic",
    "dance-macarena", "idle-dance-casual", "sit-relaxed", "idle-enthusiastic", "idle-floorsleeping",
    "emoji-thumbsup", "emoji-angry", "emoji-celebrate", "emoji-gagging", "emoji-cursing",
    "idle-loop-sitfloor", "idle-sad", "idle-angry", "emote-think", "emote-happy",
    "dance-russian", "idle-loop-tired", "emote-telekinesis", "emote-teleporting", "emote-maniac",
    "emote-energyball", "emote-snake", "dance-weird", "dance-pinguin", "emote-bow",
    "emote-curtsy", "emote-snowangel", "emote-confused", "emote-thumbsup", "emote-wave",
    "emote-pointdown", "emote-pointup", "emote-relax", "emote-sit", "emote-headball"
]


class MyBot(BaseBot):
    def __init__(self):
        super().__init__()
        self.authorized_users: Set[str] = set()
        self.muted_users: Dict[str, datetime] = {}
        self.banned_users: Dict[str, datetime] = {}
        self.room_owner_id: str = ""
        self.bot_start_time = datetime.now()

        self.is_following: Optional[str] = None
        self.user_emote_loops: Dict[str, asyncio.Task] = {}

    async def on_start(self, session_metadata: SessionMetadata) -> None:
        logging.info("=" * 50)
        logging.info("🤖 Highrise Bot Başarıyla Başlatıldı!")
        logging.info(f"Bot ID: {session_metadata.user_id}")
        logging.info(f"Oda: {session_metadata.room_info.room_name}")
        self.room_owner_id = session_metadata.room_info.owner_id
        logging.info(f"Oda sahibi: {self.room_owner_id}")
        logging.info(f"Bağlantı zamanı: {datetime.now()}")
        logging.info("=" * 50)

        try:
            await self.highrise.chat("✅ Bot aktif! Komutlar için !help yazın.")
            logging.info("Karşılama mesajı gönderildi")
        except Exception as e:
            logging.error(f"Başlangıç mesajı gönderilemedi: {e}")

    async def on_user_leave(self, user: User) -> None:
        logging.info(f"👋 {user.username} odadan ayrıldı")

    async def on_error(self, error) -> None:
        logging.error(f"❌ Bot hatası alındı: {error}")
        logging.error("Bot yeniden bağlanmayı deneyecek...")

    async def on_disconnect(self) -> None:
        logging.warning("⚠️ Bot bağlantısı kesildi!")
        logging.warning(f"Bağlantı kesme zamanı: {datetime.now()}")

    async def on_user_join(self, user: User, position) -> None:
        await self.highrise.chat(f"🌟 Hoş geldin @{user.username}!")

    def is_authorized(self, user: User) -> bool:
        return user.id == self.room_owner_id or user.username.lower() in self.authorized_users

    async def get_user_by_username(self, username: str):
        username = username.replace("@", "").strip().lower()
        try:
            room_users = await self.highrise.get_room_users()
            if hasattr(room_users, 'content'):
                for room_user, pos in room_users.content:
                    if room_user.username.lower() == username:
                        return room_user, pos
        except Exception as e:
            logging.error(f"Kullanıcı arama hatası: {e}")
        return None, None

    def parse_time(self, time_str: str) -> Optional[int]:
        total_minutes = 0
        pattern = r'(\d+)(h|d|dk|m)'
        matches = re.findall(pattern, time_str.lower())

        for value, unit in matches:
            value = int(value)
            if unit == 'h':
                total_minutes += value * 60
            elif unit in ['d', 'dk', 'm']:
                total_minutes += value

        return total_minutes if total_minutes > 0 else None

    async def on_chat(self, user: User, message: str) -> None:
        logging.info(f"{user.username}: {message}")

        if user.id in self.muted_users:
            if datetime.now() > self.muted_users[user.id]:
                del self.muted_users[user.id]
            else:
                return

        if message.lower() == "!stop":
            if user.id in self.user_emote_loops:
                self.user_emote_loops[user.id].cancel()
                del self.user_emote_loops[user.id]
                await self.highrise.chat(f"⏹️ {user.username} emote döngüsü durduruldu!")
            return

        if message.strip().isdigit():
            emote_number = int(message.strip())
            if 1 <= emote_number <= len(EMOTES):
                if user.id in self.user_emote_loops:
                    self.user_emote_loops[user.id].cancel()

                emote_id = EMOTES[emote_number - 1]
                task = asyncio.create_task(self.emote_loop(user, emote_id))
                self.user_emote_loops[user.id] = task
                await self.highrise.chat(f"💃 {user.username} emote #{emote_number} başladı! Durdurmak için !stop")
            return

        if message.startswith("!"):
            await self.handle_command(user, message)

    async def emote_loop(self, user: User, emote_id: str):
        try:
            while True:
                try:
                    await self.highrise.send_emote(emote_id, user.id)
                except Exception as e:
                    logging.error(f"Emote hatası: {e}")
                    break
                await asyncio.sleep(5)
        except asyncio.CancelledError:
            logging.info(f"Emote döngüsü iptal edildi: {user.username}")

    async def handle_command(self, user: User, message: str) -> None:
        parts = message[1:].split()
        if not parts:
            return

        command = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []

        if command in ["help", "yardım"]:
            await self.cmd_help(user)
            return

        if not self.is_authorized(user):
            await self.highrise.chat("❌ Bu komutu kullanma yetkiniz yok!")
            return

        if command in ["summ", "summon"]:
            await self.cmd_summ(user, args)
        elif command == "tele":
            await self.cmd_tele(user, args)
        elif command == "kick":
            await self.cmd_kick(user, args)
        elif command == "mute":
            await self.cmd_mute(user, args)
        elif command == "unmute":
            await self.cmd_unmute(user, args)
        elif command == "follow":
            await self.cmd_follow(user, args)
        elif command == "stopfollow":
            await self.cmd_stopfollow(user)
        elif command == "give":
            await self.cmd_give(user, args)
        elif command == "role":
            await self.cmd_role(user, args)

    async def cmd_summ(self, user: User, args: List[str]):
        if not args:
            await self.highrise.chat("Kullanım: !summ @username")
            return

        target_user, _ = await self.get_user_by_username(args[0])
        caller_user, caller_pos = await self.get_user_by_username(user.username)

        if target_user and caller_pos:
            try:
                await self.highrise.teleport(target_user.id, caller_pos)
                await self.highrise.chat(f"✨ {target_user.username} yanınıza çekildi!")
            except Exception as e:
                await self.highrise.chat(f"❌ Hata: {str(e)}")
        else:
            await self.highrise.chat(f"❌ Kullanıcı bulunamadı!")

    async def cmd_tele(self, user: User, args: List[str]):
        if not args:
            await self.highrise.chat("Kullanım: !tele @username")
            return

        target_user, target_pos = await self.get_user_by_username(args[0])
        caller_user, caller_pos = await self.get_user_by_username(user.username)

        if target_user and target_pos and caller_user and caller_pos:
            try:
                await self.highrise.teleport(caller_user.id, target_pos)
                await self.highrise.chat(f"✨ {target_user.username} yanına ışınlandınız!")
            except Exception as e:
                await self.highrise.chat(f"❌ Hata: {str(e)}")
        else:
            await self.highrise.chat(f"❌ Kullanıcı bulunamadı!")

    async def cmd_kick(self, user: User, args: List[str]):
        if len(args) < 2:
            await self.highrise.chat("Kullanım: !kick @username 1h veya !kick @username 10d")
            return

        target_user, _ = await self.get_user_by_username(args[0])
        if target_user:
            time_str = args[1]
            minutes = self.parse_time(time_str)

            if minutes is None:
                await self.highrise.chat("❌ Geçersiz süre! Örnek: 1h (saat) veya 10d (dakika)")
                return

            try:
                await self.highrise.moderate_room(target_user.id, "kick", minutes)
                ban_until = datetime.now() + timedelta(minutes=minutes)
                self.banned_users[target_user.id] = ban_until
                await self.highrise.chat(f"👢 {target_user.username} {minutes} dakika banlandı!")
            except Exception as e:
                await self.highrise.chat(f"❌ Hata: {str(e)}")
        else:
            await self.highrise.chat(f"❌ Kullanıcı bulunamadı!")

    async def cmd_mute(self, user: User, args: List[str]):
        if len(args) < 2:
            await self.highrise.chat("Kullanım: !mute @username 1h 10dk")
            return

        target_user, _ = await self.get_user_by_username(args[0])
        if target_user:
            time_str = " ".join(args[1:])
            minutes = self.parse_time(time_str)

            if minutes is None:
                await self.highrise.chat("❌ Geçersiz süre! Örnek: 1h 10dk")
                return

            mute_until = datetime.now() + timedelta(minutes=minutes)
            self.muted_users[target_user.id] = mute_until
            await self.highrise.chat(f"🔇 {target_user.username} {minutes} dakika susturuldu!")
        else:
            await self.highrise.chat(f"❌ Kullanıcı bulunamadı!")

    async def cmd_unmute(self, user: User, args: List[str]):
        if not args:
            await self.highrise.chat("Kullanım: !unmute @username")
            return

        target_user, _ = await self.get_user_by_username(args[0])
        if target_user:
            if target_user.id in self.muted_users:
                del self.muted_users[target_user.id]
                await self.highrise.chat(f"🔊 {target_user.username} artık konuşabilir!")
            else:
                await self.highrise.chat(f"❌ Kullanıcı zaten susturulmamış!")
        else:
            await self.highrise.chat(f"❌ Kullanıcı bulunamadı!")

    async def cmd_follow(self, user: User, args: List[str]):
        if not args:
            await self.highrise.chat("Kullanım: !follow @username")
            return

        target_user, _ = await self.get_user_by_username(args[0])
        if target_user:
            self.is_following = target_user.username
            await self.highrise.chat(f"👣 {target_user.username} takip ediyorum!")
            asyncio.create_task(self.follow_loop())
        else:
            await self.highrise.chat(f"❌ Kullanıcı bulunamadı!")

    async def cmd_stopfollow(self, user: User):
        if self.is_following:
            self.is_following = None
            await self.highrise.chat("👣 Takip durduruldu!")
        else:
            await self.highrise.chat("❌ Zaten kimseyi takip etmiyorum!")

    async def follow_loop(self):
        while self.is_following:
            target_user, target_pos = await self.get_user_by_username(self.is_following)
            if target_user and target_pos:
                try:
                    await self.highrise.walk_to(target_pos)
                except Exception as e:
                    logging.error(f"Follow hatası: {e}")
            await asyncio.sleep(1.5)

    async def cmd_give(self, user: User, args: List[str]):
        if len(args) < 2:
            await self.highrise.chat("Kullanım: !give @username admin")
            return

        target_user, _ = await self.get_user_by_username(args[0])
        role = args[1].lower()

        if not target_user:
            await self.highrise.chat(f"❌ Kullanıcı bulunamadı!")
            return

        if role == "admin":
            self.authorized_users.add(target_user.username.lower())
            try:
                await self.highrise.moderate_room(target_user.id, "moderator")
                await self.highrise.chat(f"👑 {target_user.username} artık admin!")
            except Exception as e:
                await self.highrise.chat(f"✅ {target_user.username} bot yetkisi verildi! (API hatası: {e})")
        else:
            await self.highrise.chat("❌ Sadece 'admin' rolü verilebilir!")

    async def cmd_role(self, user: User, args: List[str]):
        if not args or args[0].lower() != "list":
            await self.highrise.chat("Kullanım: !role list")
            return

        try:
            room_users = await self.highrise.get_room_users()
            owner_username = None
            if hasattr(room_users, 'content'):
                for room_user, _ in room_users.content:
                    if room_user.id == self.room_owner_id:
                        owner_username = room_user.username
                        break
        except Exception as e:
            logging.error(f"Oda kullanıcıları alma hatası: {e}")
            owner_username = None

        if not self.authorized_users and not owner_username:
            await self.highrise.chat("👥 Henüz yetkili kullanıcı yok!")
            return

        admin_list = "👑 YETKİLİLER:\n"
        if owner_username:
            admin_list += f"👑 {owner_username} (Oda Sahibi)\n"

        for admin in self.authorized_users:
            admin_list += f"⭐ {admin}\n"

        await self.highrise.chat(admin_list.strip())

    async def cmd_help(self, user: User):
        if self.is_authorized(user):
            help_msg = """🤖 BOT KOMUTLARI (YETKİLİLER):

!summ @username - Kullanıcıyı yanına çek
!tele @username - Kullanıcının yanına ışınlan
!kick @username 1h - Kick (1h=saat, 10d=dakika)
!mute @username 1h 10dk - Sustur
!unmute @username - Susturmayı kaldır
!follow @username - Takip et
!stopfollow - Takibi durdur
!give @username admin - Admin yetkisi ver
!role list - Yetkilileri göster

HERKES İÇİN:
1-50 arası sayı = Emote başlat
!stop = Emote durdur"""
        else:
            help_msg = """🎮 BOT KOMUTLARI:

💃 EMOTE SİSTEMİ:
1-50 arası sayı yazın (örn: 4)
Emote sürekli tekrarlanır
!stop yazarak durdurabilirsiniz

📝 Komutlar için yetkili olmanız gerekir"""

        await self.highrise.chat(help_msg)


