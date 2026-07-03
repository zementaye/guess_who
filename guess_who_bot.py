"""
Guess Who - Telegram Group Bot v5
===================================
Run:     py -3.11 guess_who_bot.py
Install: py -3.11 -m pip install python-telegram-bot==20.7

New in v5:
  - Inactivity auto-end (10 min timeout)
  - Auto-save game state to file (crash recovery)
  - /cancel during setup
  - Difficulty modes: Easy (12) / Normal (24) / Hard (full pack)
  - /suggest: example questions for current pack
  - Pack preview in /packs
"""

import sys
import random, logging, asyncio, unicodedata, time, json, os, threading
from http.server import HTTPServer, BaseHTTPRequestHandler

# Force unbuffered output so print() and logs show up immediately on Render
sys.stdout.reconfigure(line_buffering=True)
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.error import RetryAfter, BadRequest
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)


BOT_TOKEN = os.environ.get("BOT_TOKEN")
STATS_FILE        = "stats.json"
GAMESTATE_FILE     = "active_games.json"
CUSTOM_PACKS_FILE  = "custom_packs.json"
INACTIVITY_TIMEOUT_SECONDS = 600  # 10 minutes


class FlushingStreamHandler(logging.StreamHandler):
    def emit(self, record):
        super().emit(record)
        self.flush()

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[FlushingStreamHandler(sys.stdout)]
)

# ─── PACKS ─────────────────────────────────────────────────────────────────────
BUILT_IN_PACKS = {
    "🎨 Famous Artists": [
        "Leonardo da Vinci","Michelangelo","Pablo Picasso","Vincent van Gogh",
        "Frida Kahlo","Salvador Dalí","Rembrandt","Claude Monet","Andy Warhol",
        "Raphael","Caravaggio","Edvard Munch","Gustav Klimt","Jackson Pollock",
        "Georgia O'Keeffe","Henri Matisse","Paul Cézanne","Johannes Vermeer",
        "Banksy","Wassily Kandinsky","Marc Chagall","Edgar Degas",
        "Hieronymus Bosch","Albrecht Dürer","Sandro Botticelli","Jan van Eyck",
        "El Greco","Francisco Goya","Eugene Delacroix","Auguste Renoir",
        "Georges Seurat","Paul Gauguin","Amedeo Modigliani","Egon Schiele",
        "Joan Miró","René Magritte","Mark Rothko","Jean-Michel Basquiat",
        "Keith Haring","Damien Hirst","Yayoi Kusama","Ai Weiwei",
        "Jeff Koons","Jasper Johns","Roy Lichtenstein","David Hockney",
        "Francis Bacon","Lucian Freud","Bridget Riley","Kara Walker",
        "Kerry James Marshall","Amy Sherald","Kehinde Wiley","Cindy Sherman",
        "Otto Dix","Max Ernst","Giorgio de Chirico","Willem de Kooning",
        "Barkley Hendricks","Tracy Emin",
    ],
    "⚽ Famous Footballers": [
        "Lionel Messi","Cristiano Ronaldo","Pelé","Diego Maradona","Ronaldinho",
        "Zinedine Zidane","Ronaldo Nazário","Thierry Henry","Neymar Jr",
        "Kylian Mbappé","Erling Haaland","Mohamed Salah","Robert Lewandowski",
        "Luka Modrić","Karim Benzema","Gerd Müller","Johan Cruyff",
        "Franz Beckenbauer","Paolo Maldini","Xavi Hernández","Andrés Iniesta",
        "Wayne Rooney","Zlatan Ibrahimović","Didier Drogba","Ronaldo de Lima",
        "Roberto Carlos","Cafu","Rivaldo","Romário","George Weah",
        "Samuel Etoo","Yaya Touré","Sadio Mané","Riyad Mahrez",
        "Hakim Ziyech","Achraf Hakimi","Virgil van Dijk","Kevin De Bruyne",
        "Toni Kroos","Joshua Kimmich","David Beckham","Ryan Giggs",
        "Paul Scholes","Steven Gerrard","Frank Lampard","Patrick Vieira",
        "Fabio Cannavaro","Alessandro Del Piero","Francesco Totti","Andrea Pirlo",
        "Gianluigi Buffon","Roberto Baggio","Michael Essien","Jay-Jay Okocha",
        "Nwankwo Kanu","Vinicius Jr","Rodrygo","Jude Bellingham","Phil Foden",
        "Mikel John Obi",
    ],
    "🎬 Famous Movies": [
        "The Godfather","Titanic","The Dark Knight","Forrest Gump","Inception",
        "The Lion King","Pulp Fiction","Jurassic Park","The Shawshank Redemption",
        "Avengers Endgame","Star Wars","The Matrix","Interstellar","Goodfellas",
        "Schindlers List","The Silence of the Lambs","Fight Club","Casablanca",
        "Parasite","Avatar","Gladiator","The Lord of the Rings","Spirited Away",
        "Joker","Oppenheimer","Barbie","Top Gun Maverick","Everything Everywhere",
        "No Country for Old Men","There Will Be Blood","The Departed",
        "Eternal Sunshine","Memento","Mulholland Drive","2001 A Space Odyssey",
        "Apocalypse Now","Taxi Driver","Raging Bull","Scarface","The Shining",
        "Alien","Blade Runner","Back to the Future","E.T.","Die Hard",
        "Home Alone","The Truman Show","American Beauty","Whiplash","La La Land",
        "Get Out","Black Panther","Coco","Soul","WALL-E","Finding Nemo",
        "The Grand Budapest Hotel","Moonlight","Django Unchained","12 Years a Slave",
    ],
    "🎵 Famous Musicians": [
        "Michael Jackson","Beyoncé","Eminem","Taylor Swift","Elvis Presley",
        "The Beatles","Bob Marley","Madonna","Adele","Drake","Rihanna",
        "David Bowie","Freddie Mercury","Whitney Houston","Kanye West",
        "Frank Sinatra","Ed Sheeran","Bruno Mars","Lady Gaga","Prince",
        "Tupac Shakur","The Weeknd","Billie Eilish","Jimi Hendrix",
        "Aretha Franklin","Ray Charles","James Brown","Stevie Wonder",
        "Marvin Gaye","Diana Ross","Tina Turner","Lionel Richie",
        "Johnny Cash","Bruce Springsteen","Elton John","Mick Jagger",
        "John Lennon","Paul McCartney","Bob Dylan","Kurt Cobain",
        "Amy Winehouse","Lana Del Rey","Doja Cat","Cardi B","Nicki Minaj",
        "Post Malone","Travis Scott","Kendrick Lamar","Jay-Z","Nas",
        "Snoop Dogg","50 Cent","Lil Wayne","Chris Brown","Usher",
        "Justin Bieber","Ariana Grande","Dua Lipa","Harry Styles",
        "Bad Bunny","Shakira",
    ],
    "🦸 Fictional Characters": [
        "Spider-Man","Batman","Sherlock Holmes","Harry Potter","Darth Vader",
        "James Bond","Hermione Granger","Iron Man","Frodo Baggins",
        "Elizabeth Bennet","Hannibal Lecter","The Joker","Gollum",
        "Captain Jack Sparrow","Walter White","Tyrion Lannister","Gandalf",
        "Dracula","Katniss Everdeen","Indiana Jones","Tony Montana",
        "Patrick Bateman","Atticus Finch","Don Corleone","Achilles",
        "Odysseus","Robinson Crusoe","Don Quixote","Count of Monte Cristo",
        "Zorro","Tarzan","Robin Hood","King Arthur","Merlin","Romeo","Juliet",
        "Hamlet","Macbeth","Victor Frankenstein","Dorian Gray","Mr Hyde",
        "Captain Ahab","Huckleberry Finn","Jay Gatsby","Daenerys Targaryen",
        "Jon Snow","Arya Stark","Jesse Pinkman","Tony Soprano","Don Draper",
        "Frank Underwood","Holden Caulfield","Lancelot","Shylock","Prospero",
    ],
    "🌍 World Leaders & Icons": [
        "Nelson Mandela","Mahatma Gandhi","Martin Luther King Jr","Winston Churchill",
        "Abraham Lincoln","Napoleon Bonaparte","Cleopatra","Julius Caesar",
        "Queen Elizabeth II","Barack Obama","Elon Musk","Bill Gates","Steve Jobs",
        "Albert Einstein","Stephen Hawking","Marie Curie","Malala Yousafzai",
        "Mother Teresa","Vladimir Putin","Joe Biden","Xi Jinping","Angela Merkel",
        "Oprah Winfrey","Mark Zuckerberg","Franklin Roosevelt","John F Kennedy",
        "Ronald Reagan","Margaret Thatcher","Charles de Gaulle","Mao Zedong",
        "Fidel Castro","Che Guevara","Simon Bolivar","George Washington",
        "Thomas Jefferson","Benjamin Franklin","Frederick Douglass","Harriet Tubman",
        "Rosa Parks","Malcolm X","Kofi Annan","Desmond Tutu","Haile Selassie",
        "Kwame Nkrumah","Patrice Lumumba","Thomas Sankara","Julius Nyerere",
        "Jawaharlal Nehru","Dalai Lama","Pope Francis","Jeff Bezos",
        "Warren Buffett","Larry Page","Sergey Brin","Samora Machel",
    ],
    "🏀 Famous Athletes": [
        "Michael Jordan","LeBron James","Kobe Bryant","Magic Johnson","Larry Bird",
        "Shaquille ONeal","Stephen Curry","Kevin Durant","Muhammad Ali",
        "Mike Tyson","Floyd Mayweather","Manny Pacquiao","Usain Bolt",
        "Carl Lewis","Jesse Owens","Roger Federer","Rafael Nadal",
        "Novak Djokovic","Serena Williams","Venus Williams","Tiger Woods",
        "Jack Nicklaus","Phil Mickelson","Rory McIlroy","Michael Phelps",
        "Simone Biles","Nadia Comaneci","Florence Griffith Joyner",
        "Ayrton Senna","Michael Schumacher","Lewis Hamilton","Sebastian Vettel",
        "Valentino Rossi","Lance Armstrong","Tadej Pogacar","Babe Ruth",
        "Hank Aaron","Willie Mays","Derek Jeter","Tom Brady","Joe Montana",
        "Jerry Rice","Peyton Manning","Wayne Gretzky","Mario Lemieux",
        "Bobby Orr","Gordie Howe","Pelé","Neymar Jr","Ronaldinho",
        "Ronaldo Nazário","Chris Froome","Mark Spitz","Caeleb Dressel",
    ],
    "📺 Famous TV Shows": [
        "Breaking Bad","Game of Thrones","The Wire","The Sopranos","Friends",
        "Seinfeld","The Office","Parks and Recreation","How I Met Your Mother",
        "Big Bang Theory","Greys Anatomy","House MD","Stranger Things",
        "Black Mirror","Dark","Westworld","The Crown","Downton Abbey",
        "Peaky Blinders","Sherlock","Doctor Who","Fleabag","Succession",
        "Euphoria","Squid Game","Money Heist","Narcos","Ozark",
        "Better Call Saul","Fargo","True Detective","Mindhunter","Dexter",
        "Prison Break","24","Lost","The Walking Dead","Vikings","Spartacus",
        "Rome","Band of Brothers","Chernobyl","The Boys","Invincible",
        "Arcane","Attack on Titan","Death Note","Fullmetal Alchemist",
        "One Piece","Naruto","Dragon Ball Z","Demon Slayer",
        "The Mandalorian","House of Cards","Billions","Yellowstone",
    ],
    "🎤 Famous Rappers": [
        "Tupac Shakur","The Notorious BIG","Jay-Z","Eminem","Nas",
        "Kendrick Lamar","Drake","Lil Wayne","Snoop Dogg","Dr Dre",
        "Ice Cube","50 Cent","Kanye West","Travis Scott","Post Malone",
        "Cardi B","Nicki Minaj","Missy Elliott","Lauryn Hill","Queen Latifah",
        "Run DMC","LL Cool J","Big L","Big Pun","Rakim","KRS-One",
        "Method Man","Ghostface Killah","Raekwon","GZA","Redman","DMX",
        "Ja Rule","Ludacris","T.I.","Young Jeezy","Gucci Mane","Rick Ross",
        "Meek Mill","J Cole","Big Sean","Mac Miller","A$AP Rocky",
        "Tyler the Creator","Childish Gambino","Logic","NF","21 Savage",
        "Future","Lil Baby","Gunna","Roddy Ricch","Pop Smoke","Polo G",
        "NBA YoungBoy","Lil Durk","Juice WRLD","The Weeknd",
    ],
}

# Hints per pack (used by /hint)
PACK_HINTS = {
    "🎨 Famous Artists": [
        "This person worked primarily with paint or sculpture",
        "This person lived before the 20th century",
        "This person is from Europe",
        "This person is known for a very distinctive style",
        "This person is still alive today",
    ],
    "⚽ Famous Footballers": [
        "This player is a forward",
        "This player is a midfielder or defender",
        "This player won the World Cup",
        "This player is African",
        "This player is South American",
        "This player retired before 2010",
        "This player is currently active",
    ],
    "🎬 Famous Movies": [
        "This movie won an Oscar for Best Picture",
        "This movie is from the 1990s or earlier",
        "This movie is animated",
        "This movie is based on a true story",
        "This movie has a sequel",
        "This movie is a thriller or horror",
    ],
    "🎵 Famous Musicians": [
        "This artist is primarily a singer",
        "This artist plays an instrument",
        "This artist is from the USA",
        "This artist became famous before 2000",
        "This artist has won a Grammy",
        "This artist is a group, not a solo act",
    ],
    "🦸 Fictional Characters": [
        "This character is from a book",
        "This character is from a movie",
        "This character is a villain",
        "This character has superpowers",
        "This character is from the 20th century or earlier",
    ],
    "🌍 World Leaders & Icons": [
        "This person is a political leader",
        "This person is a scientist or thinker",
        "This person is a business leader",
        "This person lived before 1900",
        "This person is still alive",
        "This person is from Africa",
        "This person is from Asia",
    ],
    "🏀 Famous Athletes": [
        "This athlete plays a team sport",
        "This athlete is a solo competitor",
        "This athlete is American",
        "This athlete competed in the Olympics",
        "This athlete is still active today",
        "This athlete retired before 2010",
    ],
    "📺 Famous TV Shows": [
        "This show is a drama",
        "This show is a comedy",
        "This show is animated",
        "This show is still airing today",
        "This show ended before 2015",
        "This show is not American",
    ],
    "🎤 Famous Rappers": [
        "This rapper is from the East Coast",
        "This rapper is from the West Coast",
        "This rapper became famous before 2000",
        "This rapper has won a Grammy",
        "This rapper is no longer alive",
        "This rapper is female",
    ],
}
DEFAULT_HINTS = [
    "This person/thing is very well known internationally",
    "Think about the decade they were most famous",
    "Consider what continent they are associated with",
]

# Example questions per pack — shown via /suggest for players who don't know what to ask
PACK_SUGGESTIONS = {
    "🎨 Famous Artists": [
        "Is this person from Europe?",
        "Did they work mainly in the 20th century?",
        "Are they known for painting (not sculpture)?",
        "Are they still alive today?",
        "Is their style considered abstract?",
    ],
    "⚽ Famous Footballers": [
        "Does this player play as a forward?",
        "Is this player South American?",
        "Has this player won a World Cup?",
        "Is this player currently active?",
        "Did this player play for a European club?",
    ],
    "🎬 Famous Movies": [
        "Was this movie released before 2000?",
        "Is this movie animated?",
        "Did this movie win an Oscar?",
        "Is this movie based on a true story?",
        "Is this movie a sequel?",
    ],
    "🎵 Famous Musicians": [
        "Is this artist a solo act (not a group)?",
        "Is this artist from the USA?",
        "Did they become famous before 2000?",
        "Have they won a Grammy?",
        "Do they primarily sing (not rap)?",
    ],
    "🦸 Fictional Characters": [
        "Is this character a villain?",
        "Does this character have superpowers?",
        "Is this character from a book originally?",
        "Is this character from a movie made after 2000?",
        "Is this character human?",
    ],
    "🌍 World Leaders & Icons": [
        "Is this person a political leader?",
        "Did this person live before 1950?",
        "Is this person from Africa?",
        "Is this person still alive?",
        "Is this person known for science rather than politics?",
    ],
    "🏀 Famous Athletes": [
        "Does this athlete play a team sport?",
        "Is this athlete American?",
        "Have they competed in the Olympics?",
        "Are they still active today?",
        "Did they become famous before 2000?",
    ],
    "📺 Famous TV Shows": [
        "Is this show a comedy?",
        "Is this show animated?",
        "Did this show air after 2010?",
        "Is this show still airing today?",
        "Is this show American?",
    ],
    "🎤 Famous Rappers": [
        "Is this rapper from the East Coast?",
        "Did they become famous before 2000?",
        "Have they won a Grammy?",
        "Is this rapper female?",
        "Are they still actively releasing music?",
    ],
}
DEFAULT_SUGGESTIONS = [
    "Is this well known in your region?",
    "Did they become famous before 2010?",
    "Are they associated with a specific country?",
]

# Difficulty -> board size
DIFFICULTY_SIZES = {"easy": 12, "normal": 24, "hard": 9999}  # hard = full pack

# ─── STATE ─────────────────────────────────────────────────────────────────────
games          = {}
custom_packs   = {}
pending_custom = {}
_answer_locks  = {}
_flip_cooldown = {}
FLIP_COOLDOWN_SECONDS = 2.0

# ─── STATS ─────────────────────────────────────────────────────────────────────

def load_stats():
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_stats(stats):
    try:
        with open(STATS_FILE, "w") as f:
            json.dump(stats, f, indent=2)
    except Exception as e:
        logging.error(f"Failed to save stats: {e}")

def record_win(chat_id, player_ids, player_names):
    stats = load_stats()
    cid   = str(chat_id)
    if cid not in stats:
        stats[cid] = {}
    for uid, name in zip(player_ids, player_names):
        key = str(uid)
        if key not in stats[cid]:
            stats[cid][key] = {"name": name, "wins": 0, "losses": 0, "draws": 0, "games": 0}
        stats[cid][key]["wins"]  += 1
        stats[cid][key]["games"] += 1
        stats[cid][key]["name"]   = name  # update name in case it changed
    save_stats(stats)

def record_loss(chat_id, player_ids, player_names):
    stats = load_stats()
    cid   = str(chat_id)
    if cid not in stats:
        stats[cid] = {}
    for uid, name in zip(player_ids, player_names):
        key = str(uid)
        if key not in stats[cid]:
            stats[cid][key] = {"name": name, "wins": 0, "losses": 0, "draws": 0, "games": 0}
        stats[cid][key]["losses"] += 1
        stats[cid][key]["games"]  += 1
        stats[cid][key]["name"]    = name
    save_stats(stats)

def record_draw(chat_id, player_ids, player_names):
    stats = load_stats()
    cid   = str(chat_id)
    if cid not in stats:
        stats[cid] = {}
    for uid, name in zip(player_ids, player_names):
        key = str(uid)
        if key not in stats[cid]:
            stats[cid][key] = {"name": name, "wins": 0, "losses": 0, "draws": 0, "games": 0}
        stats[cid][key]["draws"] += 1
        stats[cid][key]["games"] += 1
        stats[cid][key]["name"]   = name
    save_stats(stats)

# ─── GAME STATE PERSISTENCE (crash recovery) ──────────────────────────────────

def save_games_to_disk():
    """Persist active games so a crash/restart doesn't lose progress."""
    try:
        # board dicts have string keys already, so json-safe as-is
        serializable = {str(cid): g for cid, g in games.items()}
        with open(GAMESTATE_FILE, "w") as f:
            json.dump(serializable, f, indent=2)
    except Exception as e:
        logging.error(f"Failed to save game state: {e}")

def load_games_from_disk():
    """Restore active games on startup, if any were saved."""
    if not os.path.exists(GAMESTATE_FILE):
        return
    try:
        with open(GAMESTATE_FILE, "r") as f:
            data = json.load(f)
        for cid_str, g in data.items():
            games[int(cid_str)] = g
        if data:
            logging.info(f"Restored {len(data)} active game(s) from disk.")
    except Exception as e:
        logging.error(f"Failed to load game state: {e}")

def clear_saved_games_file():
    """Wipe the save file — called on clean shutdown or when no games are active."""
    try:
        if os.path.exists(GAMESTATE_FILE):
            os.remove(GAMESTATE_FILE)
    except Exception:
        pass

# ─── CUSTOM PACKS PERSISTENCE ──────────────────────────────────────────────────

def save_custom_packs():
    """Persist custom_packs so they survive bot restarts."""
    try:
        serializable = {str(cid): packs for cid, packs in custom_packs.items()}
        with open(CUSTOM_PACKS_FILE, "w") as f:
            json.dump(serializable, f, indent=2)
    except Exception as e:
        logging.error(f"Failed to save custom packs: {e}")

def load_custom_packs():
    """Restore custom_packs on startup, if any were saved."""
    if not os.path.exists(CUSTOM_PACKS_FILE):
        return
    try:
        with open(CUSTOM_PACKS_FILE, "r") as f:
            data = json.load(f)
        for cid_str, packs in data.items():
            custom_packs[int(cid_str)] = packs
        if data:
            logging.info(f"Restored custom packs for {len(data)} group(s) from disk.")
    except Exception as e:
        logging.error(f"Failed to load custom packs: {e}")

# ─── NAME MATCHING ─────────────────────────────────────────────────────────────

def normalize(s):
    s = s.lower().strip()
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s

def match_name(text, all_names):
    needle = normalize(text)
    for name in all_names:
        if normalize(name) == needle:
            return name
    for name in all_names:
        parts = [normalize(p) for p in name.split()]
        if needle in parts:
            return name
    for name in all_names:
        if needle in normalize(name):
            return name
    return None

# ─── HELPERS ───────────────────────────────────────────────────────────────────

def escape_md(text):
    for ch in ["_", "*", "`", "["]:
        text = text.replace(ch, f"\\{ch}")
    return text

def uname(user):
    name = f"@{user.username}" if user.username else user.first_name
    return escape_md(name)

def destroy_game(chat_id):
    games.pop(chat_id, None)
    if games:
        save_games_to_disk()
    else:
        clear_saved_games_file()

def touch_activity(game):
    """Mark the game as recently active — call this on any player action."""
    game["last_activity"] = time.time()

def other(t):
    return "b" if t == "a" else "a"

def current_id(game):
    return game[f"team_{game['turn_team']}_ids"]

def get_team(game, uid):
    if uid in game.get("team_a_ids", []):
        return "a"
    if uid in game.get("team_b_ids", []):
        return "b"
    return None

def team_str(game, t):
    return " & ".join(game[f"team_{t}_names"])

def yn_keyboard():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Yes", callback_data="ans|yes"),
        InlineKeyboardButton("❌ No",  callback_data="ans|no"),
    ]])

def board_keyboard(board_state):
    buttons, row = [], []
    for name, active in board_state.items():
        label = name if active else f"✗ {name}"
        row.append(InlineKeyboardButton(label, callback_data=f"flip|{name}"))
        if len(row) == 2:
            buttons.append(row); row = []
    if row: buttons.append(row)
    return InlineKeyboardMarkup(buttons)

def board_header(board_state, label):
    active = sum(1 for v in board_state.values() if v)
    total  = len(board_state)
    return f"📋 *{label}* — {active}/{total} remaining\n_Tap any name to cross off / restore_"

def pack_keyboard(chat_id):
    buttons = []
    for name in BUILT_IN_PACKS:
        buttons.append([InlineKeyboardButton(name, callback_data=f"pack|{name}")])
    for name in custom_packs.get(chat_id, {}):
        buttons.append([InlineKeyboardButton(f"📦 {name} (custom)", callback_data=f"pack|CUSTOM|{name}")])
    buttons.append([InlineKeyboardButton("🎲 Random Pack", callback_data="pack|RANDOM")])
    buttons.append([InlineKeyboardButton("🗳️ Vote on Pack (3 options)", callback_data="pack|VOTE")])
    buttons.append([InlineKeyboardButton("✏️ Create Custom Pack", callback_data="pack|CREATE")])
    return InlineKeyboardMarkup(buttons)

def mode_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👤 1v1 — Two players",  callback_data="mode|1v1")],
        [InlineKeyboardButton("👥 2v2 — Two teams",    callback_data="mode|2v2")],
    ])

def difficulty_keyboard(pool_size):
    hard_label = f"🔥 Hard — Full pack ({pool_size})"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🟢 Easy — 12 names",   callback_data="diff|easy")],
        [InlineKeyboardButton("🟡 Normal — 24 names", callback_data="diff|normal")],
        [InlineKeyboardButton(hard_label,              callback_data="diff|hard")],
    ])

def vote_keyboard(pack_options, votes):
    buttons = []
    for pack in pack_options:
        count = votes.get(pack, 0)
        buttons.append([InlineKeyboardButton(
            f"{pack} {'🔵' * count} ({count})",
            callback_data=f"vote|{pack}"
        )])
    buttons.append([InlineKeyboardButton("✅ Use winning pack now", callback_data="vote|CONFIRM")])
    return InlineKeyboardMarkup(buttons)

def lobby_text(game):
    a_names = game["team_a_names"] or []
    b_names = game["team_b_names"] or []
    mode    = game["mode"]
    lines   = [f"🎭 *Guess Who Lobby*\nPack: *{game['pack_name']}* | Mode: *{mode}*\n"]
    if mode == "1v1":
        lines.append(f"👤 Player 1: {a_names[0] if a_names else '_(waiting)_'}")
        lines.append(f"👤 Player 2: {b_names[0] if b_names else '_(waiting)_'}")
    else:
        a1 = a_names[0] if len(a_names) > 0 else "_(waiting)_"
        a2 = a_names[1] if len(a_names) > 1 else "_(waiting)_"
        b1 = b_names[0] if len(b_names) > 0 else "_(waiting)_"
        b2 = b_names[1] if len(b_names) > 1 else "_(waiting)_"
        lines.append(f"👥 Team A: {a1}, {a2}")
        lines.append(f"👥 Team B: {b1}, {b2}")
    needed = (2 if mode == "1v1" else 4) - len(a_names) - len(b_names)
    lines.append(f"\n_{needed} more player(s) need to /join_" if needed > 0 else "\n_All players ready!_")
    return "\n".join(lines)

def game_instructions():
    return (
        "📖 *How to play:*\n"
        "• End your message with *?* to ask a question\n"
        "• Type a name in *ALL CAPS* to guess (e.g. `MESSI`)\n"
        "• /board — tap-to-flip elimination board\n"
        "• /history — review all questions asked\n"
        "• /hint — get one vague clue (once per game per team)\n"
        "• /guess <name> — alternative way to guess"
    )

def series_header(game):
    sa = game["series_wins_a"]
    sb = game["series_wins_b"]
    ta = team_str(game, "a")
    tb = team_str(game, "b")
    return f"📊 *Series:* Team A ({ta}) *{sa}* — *{sb}* Team B ({tb})"

def log_qa(game, question, asker, answer, answerer):
    game["history"].append({
        "q": question, "asker": asker,
        "a": answer,   "answerer": answerer,
    })

def history_text(game):
    if not game["history"]:
        return "📜 No questions asked yet."
    lines = ["📜 *Question History:*\n"]
    for i, e in enumerate(game["history"], 1):
        emoji = "✅" if e["a"] == "yes" else "❌"
        lines.append(f"*{i}.* _{e['q']}_\n   → {emoji} {'Yes' if e['a'] == 'yes' else 'No'} _({e['answerer']})_")
    return "\n".join(lines)

def get_hint(pack_name):
    hints = PACK_HINTS.get(pack_name, DEFAULT_HINTS)
    return random.choice(hints)

# ─── TIMER ─────────────────────────────────────────────────────────────────────

async def run_turn_timer(chat_id, turn_number, ctx):
    """Warns the current team at 60s and 90s if they haven't acted yet."""
    game = games.get(chat_id)
    if not game:
        return
    await asyncio.sleep(60)
    game = games.get(chat_id)
    if not game or game["status"] != "playing" or game["turn_number"] != turn_number:
        return
    team     = game["turn_team"]
    tname    = team_str(game, team)
    tletter  = "A" if team == "a" else "B"
    try:
        await ctx.bot.send_message(
            chat_id,
            f"⏰ *Team {tletter} ({tname})* — you've been thinking for 60 seconds!\n"
            f"Ask a question with *?* or guess in *ALL CAPS*!",
            parse_mode="Markdown"
        )
    except Exception:
        pass
    await asyncio.sleep(30)
    game = games.get(chat_id)
    if not game or game["status"] != "playing" or game["turn_number"] != turn_number:
        return
    try:
        await ctx.bot.send_message(
            chat_id,
            f"⏰⏰ *Team {tletter} ({tname})* — 90 seconds and still waiting! "
            f"The other team is getting impatient 😅",
            parse_mode="Markdown"
        )
    except Exception:
        pass

def start_timer(chat_id, ctx):
    game = games.get(chat_id)
    if not game:
        return
    game["turn_number"] += 1
    asyncio.ensure_future(run_turn_timer(chat_id, game["turn_number"], ctx))

# ─── GAME RESULT HANDLER ───────────────────────────────────────────────────────

async def handle_round_result(chat_id, ctx, winning_team, is_draw=False):
    """Handle end of a round — update series, check if series is over."""
    game     = games.get(chat_id)
    if not game:
        return

    questions_asked = len(game["history"])
    ta = team_str(game, "a")
    tb = team_str(game, "b")
    round_num = game["current_round"]

    # Record round result
    if is_draw:
        game["series_wins_a"] += 0
        game["series_wins_b"] += 0
        round_msg = f"🤝 *Round {round_num} — DRAW!*\n({questions_asked} questions asked)"
    elif winning_team == "a":
        game["series_wins_a"] += 1
        round_msg = (
            f"🏆 *Round {round_num} — Team A ({ta}) wins!*\n"
            f"({questions_asked} questions asked)"
        )
    else:
        game["series_wins_b"] += 1
        round_msg = (
            f"🏆 *Round {round_num} — Team B ({tb}) wins!*\n"
            f"({questions_asked} questions asked)"
        )

    sa = game["series_wins_a"]
    sb = game["series_wins_b"]

    await ctx.bot.send_message(chat_id, round_msg + f"\n\n{series_header(game)}", parse_mode="Markdown")

    # Check if series is won (first to 2)
    if sa >= 2 or sb >= 2:
        series_winner = "a" if sa >= 2 else "b"
        winner_str    = team_str(game, series_winner)
        loser_team    = other(series_winner)
        loser_str     = team_str(game, loser_team)

        # Record stats
        record_win(chat_id, game[f"team_{series_winner}_ids"], game[f"team_{series_winner}_names"])
        record_loss(chat_id, game[f"team_{loser_team}_ids"], game[f"team_{loser_team}_names"])

        summary = (
            f"🎉 *SERIES OVER!*\n\n"
            f"🏆 *Team {'A' if series_winner == 'a' else 'B'} ({winner_str}) wins the series {sa}-{sb}!*\n\n"
            f"📊 *Game Summary:*\n"
            f"• Rounds played: {round_num}\n"
            f"• Total questions: {questions_asked}\n"
            f"• Team A rounds: {sa}\n"
            f"• Team B rounds: {sb}"
        )
        await ctx.bot.send_message(chat_id, summary, parse_mode="Markdown")

        # Rematch button
        rematch_kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("🔄 Rematch! (same players & pack)", callback_data="rematch")
        ]])
        await ctx.bot.send_message(
            chat_id,
            "Want to go again?",
            reply_markup=rematch_kb
        )
        destroy_game(chat_id)

    elif is_draw and sa == sb:
        # Continue series — next round
        await next_round(chat_id, ctx)
    else:
        # Continue series — next round
        await next_round(chat_id, ctx)

async def next_round(chat_id, ctx):
    """Start the next round in the series."""
    game = games.get(chat_id)
    if not game:
        return

    game["current_round"] += 1
    pool       = game["all_names"]
    board_size = min(DIFFICULTY_SIZES.get(game.get("difficulty", "normal"), 24), len(pool))
    names      = random.sample(pool, board_size)

    secrets = random.sample(names, 2)
    game["team_a_secret"] = secrets[0]
    game["team_b_secret"] = secrets[1]
    game["team_a_board"]  = {n: True for n in names}
    game["team_b_board"]  = {n: True for n in names}
    game["turn_team"]     = random.choice(["a", "b"])
    game["waiting_answer"]= False
    game["history"]       = []
    game["pending_draw"]  = False
    game["winning_team"]  = None
    game["hint_used_a"]   = False
    game["hint_used_b"]   = False
    game["turn_number"]   = 0

    sa    = game["series_wins_a"]
    sb    = game["series_wins_b"]
    ta    = team_str(game, "a")
    tb    = team_str(game, "b")
    tname = team_str(game, game["turn_team"])
    tl    = "A" if game["turn_team"] == "a" else "B"

    # DM new secrets
    dm_fail = []
    for team in ["a", "b"]:
        secret = game[f"team_{team}_secret"]
        for pid in game[f"team_{team}_ids"]:
            try:
                await ctx.bot.send_message(
                    pid,
                    f"🔄 *Round {game['current_round']} starting!*\n\n"
                    f"🔒 Your new secret: *{secret}*\n_Don't tell anyone!_ 🤫",
                    parse_mode="Markdown"
                )
            except Exception:
                pname = game[f"team_{team}_names"][game[f"team_{team}_ids"].index(pid)]
                dm_fail.append(pname)

    msg = (
        f"🔄 *Round {game['current_round']} — BEGIN!*\n\n"
        f"{series_header(game)}\n\n"
        f"New secrets sent via DM 🔒\n"
        f"🎲 *Team {tl} ({tname}) goes first!*\n\n"
        + game_instructions()
    )
    if dm_fail:
        msg += f"\n\n⚠️ Couldn't DM: {', '.join(dm_fail)}"

    await ctx.bot.send_message(chat_id, msg, parse_mode="Markdown")
    start_timer(chat_id, ctx)

# ─── GUESS PROCESSOR ───────────────────────────────────────────────────────────

async def process_guess(update, ctx, game, chat_id, uid, guess_text):
    touch_activity(game)
    team = get_team(game, uid)
    if not team:
        return

    # Draw check phase
    if game["pending_draw"]:
        if team == game["winning_team"]:
            await update.message.reply_text("⏳ Wait — the other team gets their final guess!")
            return
        matched = match_name(guess_text, game["all_names"])
        if not matched:
            await update.message.reply_text(
                f"❓ *{escape_md(guess_text)}* doesn't match any name. Try again!",
                parse_mode="Markdown"
            )
            return
        wt      = game["winning_team"]
        lt      = other(wt)
        correct = game[f"team_{wt}_secret"]
        guesser = team_str(game, lt)

        await update.message.reply_text(
            f"🎯 *{guesser}* goes for the draw... *{escape_md(matched)}!*",
            parse_mode="Markdown"
        )

        if matched.lower() == correct.lower():
            await ctx.bot.send_message(
                chat_id,
                f"🤝 *IT'S A DRAW!*\n*{guesser}* correctly guessed *{escape_md(correct)}*!\n\n"
                + series_header(game),
                parse_mode="Markdown"
            )
            # Record draws for both teams
            record_draw(chat_id, game["team_a_ids"] + game["team_b_ids"],
                        game["team_a_names"] + game["team_b_names"])
            await handle_round_result(chat_id, ctx, None, is_draw=True)
        else:
            wt_str = team_str(game, wt)
            await ctx.bot.send_message(
                chat_id,
                f"❌ *Wrong!* The answer was *{escape_md(correct)}*.\n"
                f"🏆 *Team {'A' if wt == 'a' else 'B'} ({wt_str}) wins the round!*",
                parse_mode="Markdown"
            )
            await handle_round_result(chat_id, ctx, wt)
        return

    if team != game["turn_team"]:
        await update.message.reply_text("⏳ It's not your team's turn!")
        return
    if game["waiting_answer"]:
        await update.message.reply_text("⏳ Wait for the other team to answer first.")
        return

    matched = match_name(guess_text, game["all_names"])
    if not matched:
        await update.message.reply_text(
            f"❓ *{escape_md(guess_text)}* doesn't match any name in the pack.\n"
            f"Try the full name, last name, or check spelling!",
            parse_mode="Markdown"
        )
        return

    opp_team    = other(team)
    correct     = game[f"team_{opp_team}_secret"]
    guesser_str = team_str(game, team)
    opp_str     = team_str(game, opp_team)

    await update.message.reply_text(
        f"🎯 *{guesser_str}* guesses... *{escape_md(matched)}!*",
        parse_mode="Markdown"
    )

    if matched.lower() == correct.lower():
        game["pending_draw"]   = True
        game["winning_team"]   = team
        own_correct            = game[f"team_{team}_secret"]

        await ctx.bot.send_message(
            chat_id,
            f"🎉 *CORRECT!* {opp_str}'s character was *{escape_md(correct)}*!\n\n"
            f"*{opp_str}* — one final guess to force a draw!\n"
            f"Type in *ALL CAPS* or use /guess",
            parse_mode="Markdown"
        )
        for pid in game[f"team_{team}_ids"]:
            try:
                await ctx.bot.send_message(
                    pid,
                    f"🔒 Reminder — your team's secret was: *{escape_md(own_correct)}*",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
    else:
        # Wrong guess — lose the turn
        game["turn_team"] = opp_team
        opp_turn_str      = team_str(game, opp_team)
        tl                = "A" if opp_team == "a" else "B"
        await ctx.bot.send_message(
            chat_id,
            f"💥 *WRONG!* {escape_md(matched)} is not the answer.\n\n"
            f"❌ *{guesser_str}* loses their turn!\n"
            f"➡️ *Team {tl} ({opp_turn_str})'s turn!*",
            parse_mode="Markdown"
        )
        start_timer(chat_id, ctx)

# ─── COMMANDS ──────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        await update.message.reply_text(
            "✅ Done! I can now DM you your secret character when a game starts.\n\n"
            "Go to your group and use /newgame 🎭"
        )
    else:
        await update.message.reply_text(
            "🎭 *Guess Who Bot*\n\n"
            "/newgame — Start a new game\n"
            "/join — Join the waiting game\n"
            "/board — Tap-to-flip elimination board\n"
            "/history — See all questions asked\n"
            "/hint — Get a vague clue (once per game)\n"
            "/guess <name> — Make a final guess\n"
            "/leaderboard — Top players in this group\n"
            "/mystats — Your personal stats\n"
            "/endgame — End the current game\n"
            "/addpack — Create a custom name pack\n"
            "/packs — List all packs\n\n"
            + game_instructions() +
            "\n\n⚠️ Each player must DM me /start once so I can send secret characters!",
            parse_mode="Markdown"
        )

async def cmd_newgame(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        await update.message.reply_text("Use this in a group chat!")
        return
    chat_id = update.effective_chat.id
    user    = update.effective_user
    if games.get(chat_id):
        await update.message.reply_text("⚠️ A game is already running! Use /endgame first.")
        return
    games[chat_id] = {
        "status": "selecting_pack", "creator": user.id, "mode": None,
        "difficulty": "normal",
        "team_a_ids": [], "team_a_names": [],
        "team_b_ids": [], "team_b_names": [],
        "team_a_secret": None, "team_b_secret": None,
        "team_a_board": None, "team_b_board": None,
        "turn_team": None, "waiting_answer": False,
        "pack_name": None, "all_names": [], "history": [],
        "pending_draw": False, "winning_team": None,
        "hint_used_a": False, "hint_used_b": False,
        "series_wins_a": 0, "series_wins_b": 0,
        "current_round": 1, "turn_number": 0,
        "vote_options": [], "votes": {}, "voters": [],
        "lobby_msg_id": None,
        "last_activity": time.time(),
    }
    await update.message.reply_text(
        f"🎭 *{uname(user)} is starting Guess Who!*\n\nPick a pack:",
        reply_markup=pack_keyboard(chat_id),
        parse_mode="Markdown"
    )

async def cmd_join(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        await update.message.reply_text("Use this in a group chat!")
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    name    = uname(update.effective_user)
    game    = games.get(chat_id)

    if not game:
        await update.message.reply_text("No game waiting. Use /newgame first.")
        return
    if game["status"] in ("selecting_pack", "selecting_mode", "selecting_difficulty", "voting"):
        await update.message.reply_text("⏳ Waiting for host to finish setup.")
        return
    if game["status"] != "waiting_players":
        await update.message.reply_text("A game is already in progress!")
        return
    touch_activity(game)

    all_ids = game["team_a_ids"] + game["team_b_ids"]
    if uid in all_ids:
        await update.message.reply_text("You're already in!")
        return

    mode = game["mode"]
    if mode == "1v1":
        if not game["team_a_ids"]:
            game["team_a_ids"].append(uid); game["team_a_names"].append(name)
        elif not game["team_b_ids"]:
            game["team_b_ids"].append(uid); game["team_b_names"].append(name)
        else:
            await update.message.reply_text("Game is full!"); return
    elif mode == "2v2":
        a, b = len(game["team_a_ids"]), len(game["team_b_ids"])
        if a + b >= 4:
            await update.message.reply_text("Game is full!"); return
        if a < 2:
            game["team_a_ids"].append(uid); game["team_a_names"].append(name)
        else:
            game["team_b_ids"].append(uid); game["team_b_names"].append(name)

    # Update lobby message
    total   = len(game["team_a_ids"]) + len(game["team_b_ids"])
    needed  = (2 if mode == "1v1" else 4)
    if game.get("lobby_msg_id"):
        try:
            await ctx.bot.edit_message_text(
                lobby_text(game), chat_id=chat_id,
                message_id=game["lobby_msg_id"], parse_mode="Markdown"
            )
        except Exception:
            pass

    if total >= needed:
        await ctx.bot.send_message(chat_id, "✅ All players ready! Starting... 🎲")
        await begin_game(chat_id, ctx)

async def begin_game(chat_id, ctx):
    game  = games[chat_id]
    pool  = game["all_names"]
    board_size = min(DIFFICULTY_SIZES.get(game.get("difficulty", "normal"), 24), len(pool))
    names = random.sample(pool, board_size)

    secrets = random.sample(names, 2)
    game["team_a_secret"] = secrets[0]
    game["team_b_secret"] = secrets[1]
    game["team_a_board"]  = {n: True for n in names}
    game["team_b_board"]  = {n: True for n in names}
    game["turn_team"]     = random.choice(["a", "b"])
    game["status"]        = "playing"
    game["turn_number"]   = 0

    ta    = team_str(game, "a")
    tb    = team_str(game, "b")
    tname = team_str(game, game["turn_team"])
    tl    = "A" if game["turn_team"] == "a" else "B"
    mode  = "1v1" if game["mode"] == "1v1" else "2v2"

    dm_fail = []
    for team in ["a", "b"]:
        secret = game[f"team_{team}_secret"]
        for pid in game[f"team_{team}_ids"]:
            try:
                await ctx.bot.send_message(
                    pid,
                    f"🎭 Your secret character is:\n\n🔒 *{escape_md(secret)}*\n\n_Don't tell anyone!_ 🤫",
                    parse_mode="Markdown"
                )
            except Exception:
                pname = game[f"team_{team}_names"][game[f"team_{team}_ids"].index(pid)]
                dm_fail.append(pname)

    msg = (
        f"🎮 *Game started! ({mode} — Best of 3)*\n"
        f"👥 Team A: *{ta}*\n"
        f"👥 Team B: *{tb}*\n"
        f"Pack: *{game['pack_name']}* | {len(names)} names on board\n\n"
        f"🎲 *Team {tl} ({tname}) goes first!*\n\n"
        f"Secrets sent via DM 🔒\n\n"
        + game_instructions()
    )
    if dm_fail:
        msg += f"\n\n⚠️ Couldn't DM: {', '.join(dm_fail)} — send /start to me privately first!"

    await ctx.bot.send_message(chat_id, msg, parse_mode="Markdown")
    start_timer(chat_id, ctx)

async def cmd_board(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    game    = games.get(chat_id)
    if not game or game["status"] != "playing":
        await update.message.reply_text("No active game.")
        return
    team = get_team(game, uid)
    if not team:
        await update.message.reply_text("You're not in this game.")
        return
    board = game[f"team_{team}_board"]
    label = f"Team {'A' if team == 'a' else 'B'} board"
    await update.message.reply_text(
        board_header(board, label),
        reply_markup=board_keyboard(board),
        parse_mode="Markdown"
    )

async def cmd_history(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    game    = games.get(chat_id)
    if not game or game["status"] != "playing":
        await update.message.reply_text("No active game.")
        return
    await update.message.reply_text(history_text(game), parse_mode="Markdown")

async def cmd_hint(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    game    = games.get(chat_id)
    if not game or game["status"] != "playing":
        await update.message.reply_text("No active game.")
        return
    team = get_team(game, uid)
    if not team:
        await update.message.reply_text("You're not in this game.")
        return
    if game[f"hint_used_{team}"]:
        await update.message.reply_text("⚠️ Your team already used its hint this game!")
        return
    game[f"hint_used_{team}"] = True
    hint = get_hint(game["pack_name"])
    tl   = "A" if team == "a" else "B"
    await update.message.reply_text(
        f"💡 *Hint for Team {tl}:*\n_{hint}_\n\n_Each team gets one hint per game._",
        parse_mode="Markdown"
    )

async def cmd_guess(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    game    = games.get(chat_id)
    if not game or game["status"] != "playing":
        await update.message.reply_text("No active game.")
        return
    if not ctx.args:
        await update.message.reply_text("Usage: /guess <name>  e.g. /guess Rooney")
        return
    await process_guess(update, ctx, game, chat_id, uid, " ".join(ctx.args))

async def cmd_leaderboard(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    stats   = load_stats()
    cid     = str(chat_id)
    if cid not in stats or not stats[cid]:
        await update.message.reply_text("No stats yet for this group! Play some games first.")
        return
    players = sorted(stats[cid].values(), key=lambda x: (-x["wins"], x["losses"]))
    lines   = ["🏆 *Group Leaderboard:*\n"]
    medals  = ["🥇", "🥈", "🥉"]
    for i, p in enumerate(players[:10]):
        medal = medals[i] if i < 3 else f"{i+1}."
        lines.append(
            f"{medal} *{escape_md(p['name'])}* — "
            f"{p['wins']}W {p['losses']}L {p['draws']}D "
            f"({p['games']} games)"
        )
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def cmd_mystats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    uid     = str(update.effective_user.id)
    stats   = load_stats()
    cid     = str(chat_id)
    p       = stats.get(cid, {}).get(uid)
    if not p:
        await update.message.reply_text("No stats yet! Play some games first.")
        return
    wr = f"{round(p['wins']/p['games']*100)}%" if p["games"] else "N/A"
    await update.message.reply_text(
        f"📊 *Your Stats:*\n\n"
        f"🏆 Wins: {p['wins']}\n"
        f"💀 Losses: {p['losses']}\n"
        f"🤝 Draws: {p['draws']}\n"
        f"🎮 Games: {p['games']}\n"
        f"📈 Win rate: {wr}",
        parse_mode="Markdown"
    )

async def cmd_endgame(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    if not games.get(chat_id):
        await update.message.reply_text("No game running.")
        return
    destroy_game(chat_id)
    await update.message.reply_text("🛑 Game ended. Use /newgame to start a new one.")

async def cmd_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Cancel game setup before it starts (pack/mode/difficulty selection or lobby)."""
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    game    = games.get(chat_id)
    if not game:
        await update.message.reply_text("Nothing to cancel.")
        return
    if game["status"] == "playing":
        await update.message.reply_text("A game is already in progress — use /endgame instead.")
        return
    if uid != game["creator"]:
        await update.message.reply_text("Only the host who started setup can cancel it.")
        return
    destroy_game(chat_id)
    await update.message.reply_text("❎ Setup cancelled. Use /newgame to start over.")

async def cmd_suggest(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Show example questions for the current game's pack."""
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    game    = games.get(chat_id)
    if not game or game["status"] != "playing":
        await update.message.reply_text("No active game. Start one with /newgame!")
        return
    pack_name   = game["pack_name"]
    suggestions = PACK_SUGGESTIONS.get(pack_name, DEFAULT_SUGGESTIONS)
    picks       = random.sample(suggestions, min(3, len(suggestions)))
    lines = [f"💭 *Example questions for {pack_name}:*\n"]
    for q in picks:
        lines.append(f"• {q}")
    lines.append("\n_Feel free to ask your own — these are just inspiration!_")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def cmd_packs(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    lines   = ["📦 *Available Packs:*\n"]
    for name, items in BUILT_IN_PACKS.items():
        preview = ", ".join(items[:3])
        lines.append(f"{name} — {len(items)} names\n   _e.g. {escape_md(preview)}..._")
    custom = custom_packs.get(chat_id, {})
    if custom:
        lines.append("\n*Custom (this group):*")
        for name, items in custom.items():
            preview = ", ".join(items[:3])
            lines.append(f"📦 {name} — {len(items)} names\n   _e.g. {escape_md(preview)}..._")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def cmd_addpack(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        await update.message.reply_text("Use /addpack in your group.")
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    pending_custom[chat_id] = {"creator": uid, "step": "name", "pack_name": None, "members": []}
    await update.message.reply_text(
        "✏️ *Creating a custom pack!*\n\nStep 1: Send the *name* for your pack:",
        parse_mode="Markdown"
    )

async def cmd_donepack(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    pending = pending_custom.get(chat_id)
    if not pending or uid != pending["creator"]:
        await update.message.reply_text("Nothing to finalize.")
        return
    members = pending["members"]
    if len(members) < 5:
        await update.message.reply_text(f"⚠️ Only {len(members)} names — need at least 5. Keep adding!")
        return
    pack_name = pending["pack_name"]
    custom_packs.setdefault(chat_id, {})[pack_name] = members
    save_custom_packs()
    pending_custom.pop(chat_id, None)
    await update.message.reply_text(
        f"✅ *Pack '{escape_md(pack_name)}' saved!* ({len(members)} names)\n\nUse /newgame to play with it!",
        parse_mode="Markdown"
    )

# ─── CALLBACKS ─────────────────────────────────────────────────────────────────

async def handle_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    await query.answer()
    data    = query.data
    chat_id = update.effective_chat.id
    uid     = query.from_user.id
    game    = games.get(chat_id)

    # ── Rematch ─────────────────────────────────────────────────────────────
    if data == "rematch":
        if game:
            await query.answer("A game is already running!", show_alert=True)
            return
        # Reconstruct from rematch data stored on the old game (already destroyed)
        # Instead just tell them to /newgame — we can't recover old game data after destroy
        await query.edit_message_text(
            "Use /newgame to start again!\n_(Tip: the same players can /join immediately)_"
        )
        return

    # ── Pack selection ───────────────────────────────────────────────────────
    if data.startswith("pack|"):
        if not game or game["status"] != "selecting_pack":
            return
        if uid != game["creator"]:
            await query.answer("Only the host can pick the pack.", show_alert=True)
            return
        parts = data.split("|")

        if parts[1] == "CREATE":
            await query.edit_message_text("Use /addpack to create a custom pack, then /newgame again!")
            destroy_game(chat_id); return

        if parts[1] == "RANDOM":
            pack_name = random.choice(list(BUILT_IN_PACKS.keys()))
            items     = BUILT_IN_PACKS[pack_name]
        elif parts[1] == "VOTE":
            options = random.sample(list(BUILT_IN_PACKS.keys()), 3)
            game["vote_options"] = options
            game["votes"]        = {o: 0 for o in options}
            game["voters"]       = []
            game["status"]       = "voting"
            await query.edit_message_text(
                "🗳️ *Vote for a pack!* Everyone in the group can vote.\n"
                "Most votes wins. Host confirms when ready.",
                reply_markup=vote_keyboard(options, game["votes"]),
                parse_mode="Markdown"
            )
            return
        elif parts[1] == "CUSTOM":
            pack_name = parts[2]
            items     = custom_packs.get(chat_id, {}).get(pack_name, [])
        else:
            pack_name = "|".join(parts[1:])
            items     = BUILT_IN_PACKS.get(pack_name, [])

        if len(items) < 4:
            await query.answer("Not enough names in that pack!", show_alert=True)
            return

        game["pack_name"]  = pack_name
        game["all_names"]  = list(items)
        game["status"]     = "selecting_mode"
        await query.edit_message_text(
            f"✅ Pack: *{pack_name}*\n\nNow choose a game mode:",
            reply_markup=mode_keyboard(),
            parse_mode="Markdown"
        )
        return

    # ── Pack vote ────────────────────────────────────────────────────────────
    if data.startswith("vote|"):
        if not game or game["status"] != "voting":
            return
        choice = "|".join(data.split("|")[1:])

        if choice == "CONFIRM":
            if uid != game["creator"]:
                await query.answer("Only the host can confirm.", show_alert=True)
                return
            # Pick winner
            votes     = game["votes"]
            pack_name = max(votes, key=votes.get)
            items     = BUILT_IN_PACKS[pack_name]
            game["pack_name"]  = pack_name
            game["all_names"]  = list(items)
            game["status"]     = "selecting_mode"
            await query.edit_message_text(
                f"🗳️ *Vote result: {pack_name} wins!*\n\nNow choose a game mode:",
                reply_markup=mode_keyboard(),
                parse_mode="Markdown"
            )
            return

        if choice not in game["vote_options"]:
            return
        if uid in game["voters"]:
            await query.answer("You already voted!", show_alert=True)
            return
        game["voters"].append(uid)
        game["votes"][choice] = game["votes"].get(choice, 0) + 1
        await query.answer(f"Voted for {choice}!")
        try:
            await query.edit_message_text(
                "🗳️ *Vote for a pack!* Everyone can vote.\nHost confirms when ready.",
                reply_markup=vote_keyboard(game["vote_options"], game["votes"]),
                parse_mode="Markdown"
            )
        except Exception:
            pass
        return

    # ── Mode selection ───────────────────────────────────────────────────────
    if data.startswith("mode|"):
        if not game or game["status"] != "selecting_mode":
            return
        if uid != game["creator"]:
            await query.answer("Only the host can pick the mode.", show_alert=True)
            return
        mode           = data.split("|")[1]
        game["mode"]   = mode
        game["status"] = "selecting_difficulty"

        await query.edit_message_text(
            f"✅ Mode: *{'1v1' if mode == '1v1' else '2v2'}*\n\nNow choose a difficulty:",
            reply_markup=difficulty_keyboard(len(game["all_names"])),
            parse_mode="Markdown"
        )
        return

    # ── Difficulty selection ─────────────────────────────────────────────────
    if data.startswith("diff|"):
        if not game or game["status"] != "selecting_difficulty":
            return
        if uid != game["creator"]:
            await query.answer("Only the host can pick the difficulty.", show_alert=True)
            return
        diff               = data.split("|")[1]
        game["difficulty"] = diff
        game["status"]     = "waiting_players"
        need               = 2 if game["mode"] == "1v1" else 4
        diff_label         = {"easy": "🟢 Easy (12)", "normal": "🟡 Normal (24)", "hard": "🔥 Hard (full pack)"}[diff]

        sent = await ctx.bot.send_message(chat_id, lobby_text(game), parse_mode="Markdown")
        game["lobby_msg_id"] = sent.message_id

        await query.edit_message_text(
            f"✅ Difficulty: *{diff_label}* | Need {need} players to /join!",
            parse_mode="Markdown"
        )
        return

    # ── Board flip ───────────────────────────────────────────────────────────
    if data.startswith("flip|"):
        if not game or game["status"] != "playing":
            return
        name = "|".join(data.split("|")[1:])
        team = get_team(game, uid)
        if not team:
            await query.answer("You're not in this game.", show_alert=True)
            return
        now  = time.time()
        last = _flip_cooldown.get(uid, 0)
        if now - last < FLIP_COOLDOWN_SECONDS:
            await query.answer("Slow down a little! ⏳")
            return
        _flip_cooldown[uid] = now
        touch_activity(game)
        board = game[f"team_{team}_board"]
        if name not in board:
            await query.answer("Not found.", show_alert=True)
            return
        board[name] = not board[name]
        state  = "restored ✅" if board[name] else "crossed off ✗"
        active = sum(1 for v in board.values() if v)
        await query.answer(f"{name} {state} — {active} remaining")
        label = f"Team {'A' if team == 'a' else 'B'} board"
        try:
            await query.edit_message_text(
                board_header(board, label),
                reply_markup=board_keyboard(board),
                parse_mode="Markdown"
            )
        except RetryAfter as e:
            await asyncio.sleep(e.retry_after + 0.5)
            try:
                await query.edit_message_text(
                    board_header(board, label),
                    reply_markup=board_keyboard(board),
                    parse_mode="Markdown"
                )
            except Exception:
                pass
        except Exception:
            pass
        return

    # ── Yes / No answer ──────────────────────────────────────────────────────
    if data.startswith("ans|"):
        if not game or game["status"] != "playing":
            await query.answer("No active game.", show_alert=True)
            return
        if chat_id not in _answer_locks:
            _answer_locks[chat_id] = asyncio.Lock()
        lock = _answer_locks[chat_id]
        if lock.locked():
            await query.answer("Already being processed!", show_alert=True)
            return
        async with lock:
            game = games.get(chat_id)
            if not game or game["status"] != "playing" or not game["waiting_answer"]:
                await query.answer("Already answered!", show_alert=True)
                return
            opp_team = other(game["turn_team"])
            if uid not in game[f"team_{opp_team}_ids"]:
                await query.answer("It's not your team's turn to answer!", show_alert=True)
                return
            is_yes   = data.split("|")[1] == "yes"
            emoji    = "✅ Yes" if is_yes else "❌ No"
            answerer = uname(query.from_user)
            log_qa(game, game.get("last_question","?"), game.get("last_asker","?"),
                   "yes" if is_yes else "no", answerer)
            game["waiting_answer"] = False
            game["turn_team"]      = opp_team
            tl                     = "A" if opp_team == "a" else "B"
            new_turn_str           = team_str(game, opp_team)
            for attempt in range(2):
                try:
                    await query.edit_message_text(
                        f"💬 *{answerer}* answered: {emoji}",
                        parse_mode="Markdown"
                    )
                    break
                except Exception as e:
                    if "429" in str(e) and attempt == 0:
                        await asyncio.sleep(2)
            await ctx.bot.send_message(
                chat_id,
                f"➡️ *Team {tl} ({new_turn_str})'s turn!*\n"
                f"Ask with *?*, check /board, /history, /hint, or guess in *ALL CAPS*!",
                parse_mode="Markdown"
            )
            start_timer(chat_id, ctx)
        return

# ─── MESSAGE HANDLER ───────────────────────────────────────────────────────────

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        await update.message.reply_text("I work in group chats! Use /newgame in your group 🎭")
        return
    chat_id = update.effective_chat.id
    uid     = update.effective_user.id
    if not update.message or not update.message.text:
        return
    text = update.message.text.strip()

    # Custom pack creation
    pending = pending_custom.get(chat_id)
    if pending and uid == pending["creator"]:
        if pending["step"] == "name":
            pending["pack_name"] = text
            pending["step"]      = "members"
            await update.message.reply_text(
                f"✅ Pack name: *{escape_md(text)}*\n\nNow send names *one by one*.\nType /donepack when done (min 5).",
                parse_mode="Markdown"
            )
            return
        elif pending["step"] == "members":
            pending["members"].append(text)
            count = len(pending["members"])
            await update.message.reply_text(f"✅ Added: *{escape_md(text)}* ({count} so far)", parse_mode="Markdown")
            return

    game = games.get(chat_id)
    if not game or game["status"] != "playing":
        return
    team = get_team(game, uid)
    if not team:
        return

    # ALL CAPS guess
    stripped = text.replace(" ","").replace(".","").replace("!","").replace("'","").replace("-","")
    if stripped.isupper() and any(c.isalpha() for c in stripped):
        matched = match_name(text, game["all_names"])
        if matched:
            await process_guess(update, ctx, game, chat_id, uid, text)
        return

    # Question (ends with ?)
    if not text.endswith("?"):
        return
    if game["pending_draw"]:
        return
    if team != game["turn_team"]:
        return
    if game["waiting_answer"]:
        return

    asker_name = uname(update.effective_user)
    opp_team   = other(team)
    opp_str    = team_str(game, opp_team)

    touch_activity(game)
    game["waiting_answer"] = True
    game["last_question"]  = text
    game["last_asker"]     = asker_name

    await update.message.reply_text(
        f"❓ *{asker_name}* asks:\n_{escape_md(text)}_\n\n*{opp_str}*, your answer?",
        reply_markup=yn_keyboard(),
        parse_mode="Markdown"
    )

# ─── ERROR HANDLER ─────────────────────────────────────────────────────────────

async def error_handler(update, ctx):
    from telegram.error import BadRequest
    err = ctx.error
    if isinstance(err, RetryAfter):
        logging.warning(f"Rate limited. Waiting {err.retry_after}s...")
        await asyncio.sleep(err.retry_after + 1)
    elif isinstance(err, BadRequest):
        logging.warning(f"BadRequest (Markdown issue?): {err}")
    else:
        logging.error(f"Unhandled error: {err}", exc_info=err)

# ─── MAIN ──────────────────────────────────────────────────────────────────────

async def inactivity_watcher(app):
    """Background loop — ends games that have been untouched for too long."""
    while True:
        await asyncio.sleep(60)  # check every minute
        now = time.time()
        for chat_id in list(games.keys()):
            game = games.get(chat_id)
            if not game:
                continue
            last = game.get("last_activity", now)
            if now - last > INACTIVITY_TIMEOUT_SECONDS:
                try:
                    await app.bot.send_message(
                        chat_id,
                        "🛑 *Game auto-ended due to inactivity (10+ minutes).*\n"
                        "Use /newgame to start a fresh one!",
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass
                destroy_game(chat_id)
            else:
                save_games_to_disk()

async def heartbeat_logger():
    """Prints a heartbeat every 30s so we can see exactly when/if the process dies."""
    count = 0
    while True:
        await asyncio.sleep(30)
        count += 1
        print(f"💓 Heartbeat #{count} - bot still alive, {len(games)} active game(s)", flush=True)

async def post_init(app):
    commands = [
        BotCommand("newgame",     "Start a new Guess Who game"),
        BotCommand("join",        "Join the waiting game"),
        BotCommand("board",       "Open your tap-to-flip board"),
        BotCommand("history",     "See all questions asked"),
        BotCommand("hint",        "Get a vague clue (once per game)"),
        BotCommand("suggest",     "See example questions for this pack"),
        BotCommand("guess",       "Make a final guess"),
        BotCommand("leaderboard", "Top players in this group"),
        BotCommand("mystats",     "Your personal win/loss stats"),
        BotCommand("endgame",     "End the current game"),
        BotCommand("cancel",      "Cancel game setup before it starts"),
        BotCommand("packs",       "List all available packs"),
        BotCommand("addpack",     "Create a custom name pack"),
        BotCommand("donepack",    "Finish adding names to custom pack"),
        BotCommand("start",       "Show help"),
    ]
    await app.bot.set_my_commands(commands)
    load_games_from_disk()
    load_custom_packs()
    asyncio.ensure_future(inactivity_watcher(app))
    asyncio.ensure_future(heartbeat_logger())

def main():
    # Render's free tier only keeps WEB services awake (not background workers).
    # This tiny HTTP server makes Render treat the bot as a web service so the
    # free tier applies. It does nothing except respond "OK" to pings.
    class PingHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Guess Who bot is alive!")
        def log_message(self, format, *args):
            pass  # silence noisy request logs

    port = int(os.environ.get("PORT", 8080))
    try:
        server = HTTPServer(("0.0.0.0", port), PingHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"🌐 Keep-alive web server running on port {port}", flush=True)
    except Exception as e:
        print(f"⚠️ Failed to start keep-alive server on port {port}: {e}", flush=True)

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start",       cmd_start))
    app.add_handler(CommandHandler("help",        cmd_start))
    app.add_handler(CommandHandler("newgame",     cmd_newgame))
    app.add_handler(CommandHandler("join",        cmd_join))
    app.add_handler(CommandHandler("board",       cmd_board))
    app.add_handler(CommandHandler("history",     cmd_history))
    app.add_handler(CommandHandler("hint",        cmd_hint))
    app.add_handler(CommandHandler("suggest",     cmd_suggest))
    app.add_handler(CommandHandler("guess",       cmd_guess))
    app.add_handler(CommandHandler("leaderboard", cmd_leaderboard))
    app.add_handler(CommandHandler("mystats",     cmd_mystats))
    app.add_handler(CommandHandler("endgame",     cmd_endgame))
    app.add_handler(CommandHandler("cancel",      cmd_cancel))
    app.add_handler(CommandHandler("packs",       cmd_packs))
    app.add_handler(CommandHandler("addpack",     cmd_addpack))
    app.add_handler(CommandHandler("donepack",    cmd_donepack))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)
    print("🎭 Guess Who bot running! Ctrl+C to stop.")
    app.run_polling()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"🔥 FATAL CRASH: {e}", flush=True)
        import traceback
        traceback.print_exc()
        raise
