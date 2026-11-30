"""Built-in knowledge used when no AI key is configured (and as hints for the AI).

GENRES: keyword -> genre profile. CITIES: streets with search queries for stock footage.
"""
import random

# Each genre: YouTube search query (step 1), music prompt tuned for young listeners with heavy bass
# (step 2), and a neon palette for the audio visualizer (step 4).
GENRES = {
    "Vinahouse": {
        "query": "vinahouse remix", "keywords": ["vinahouse", "remix", "dj", "nonstop", "bay phòng", "bass"],
        "bpm": 132, "mood": "sôi động, phấn khích", "scene": "night",
        "music_prompt": "Hard-hitting Vietnamese vinahouse club banger at 132 BPM, massive deep sub-bass and punchy "
                        "distorted kick, bouncy offbeat bass stabs, catchy oriental flute and supersaw lead hook, "
                        "long tension build-ups into huge drops, TikTok viral party energy for young listeners, "
                        "loud modern club mastering, instrumental",
        "palette": ["0xff00cc", "0x00e5ff", "0xffe600", "0x7c3aed"],
        "titles": ["Đêm Nay Không Ngủ", "Nhịp Phố Đêm", "Bay Cùng Ánh Đèn", "Sóng Bass Sài Gòn", "Quẩy Tới Sáng"],
    },
    "Lofi Chill": {
        "query": "lofi chill nhạc việt", "keywords": ["lofi", "lo-fi", "chill", "thư giãn", "speed up", "slowed"],
        "bpm": 84, "mood": "nhẹ nhàng, chill, hoài niệm", "scene": "rain",
        "music_prompt": "Dreamy lofi chill beat at 84 BPM, deep warm sub-bass that hits hard, punchy dusty kick and "
                        "crisp snare, mellow Rhodes chords, catchy nostalgic piano hook, vinyl crackle and soft rain, "
                        "late-night city vibe that young listeners loop for hours, instrumental",
        "palette": ["0xff9ad5", "0xa78bfa", "0x60a5fa", "0x5eead4"],
        "titles": ["Mưa Trên Phố Cũ", "Cà Phê Lúc 2 Giờ", "Góc Phố Bình Yên", "Chiều Hoài Niệm", "Đèn Đường Và Em"],
    },
    "Ballad": {
        "query": "ballad việt", "keywords": ["ballad", "acoustic", "buồn", "tình", "piano"],
        "bpm": 74, "mood": "sâu lắng, lãng mạn", "scene": "evening",
        "music_prompt": "Emotional modern Vietnamese pop ballad at 74 BPM, beautiful piano and acoustic guitar, "
                        "lush strings, warm deep bass and soft punchy drums in the chorus, unforgettable melodic hook, "
                        "heartfelt and romantic, instrumental",
        "palette": ["0xffb703", "0xfb6f92", "0xffc6ff", "0xff8fab"],
        "titles": ["Lời Chưa Nói", "Phố Vắng Em", "Hoàng Hôn Cuối Cùng", "Thương Một Người", "Hẹn Kiếp Sau"],
    },
    "Rap / Hip-hop": {
        "query": "rap việt", "keywords": ["rap", "hiphop", "hip hop", "trap", "drill"],
        "bpm": 140, "mood": "mạnh mẽ, tự tin, ngầu", "scene": "night",
        "music_prompt": "Hard trap beat at 140 BPM, booming distorted 808 bass slides, knocking kick, rapid hi-hat "
                        "rolls, dark catchy bell and synth melody, aggressive street energy loved by Gen Z, "
                        "loud punchy mix, instrumental",
        "palette": ["0xff1744", "0xff9100", "0xd500f9", "0xffea00"],
        "titles": ["Đường Phố Của Tao", "Không Dừng Lại", "Đèn Neon", "Lên Đỉnh", "Chất Riêng"],
    },
    "EDM": {
        "query": "edm remix", "keywords": ["edm", "house", "dance", "electronic", "future"],
        "bpm": 128, "mood": "bùng nổ, rực rỡ", "scene": "night",
        "music_prompt": "Festival EDM anthem at 128 BPM, euphoric supersaw chords, pumping sidechained sub-bass, "
                        "punchy kick, catchy vocal-chop style lead hook, massive build-up and explosive drop, "
                        "high energy for young party crowds, loud modern mastering, instrumental",
        "palette": ["0x00f5d4", "0x9b5de5", "0xf15bb5", "0xfee440"],
        "titles": ["Chạm Tới Bầu Trời", "Năng Lượng Mới", "Đêm Rực Sáng", "Không Giới Hạn", "Bùng Cháy"],
    },
    "V-Pop": {
        "query": "vpop nhạc trẻ", "keywords": ["vpop", "v-pop", "nhạc trẻ"],
        "bpm": 108, "mood": "tươi vui, bắt tai", "scene": "day",
        "music_prompt": "Catchy modern Vietnamese pop at 108 BPM, groovy deep bassline, punchy drums, bright synths "
                        "and plucky guitar, super memorable sing-along hook, feel-good summer vibe for Gen Z, "
                        "polished loud mix, instrumental",
        "palette": ["0xff4d6d", "0x4cc9f0", "0xb8f35d", "0xffd60a"],
        "titles": ["Nắng Trên Vai", "Ngày Đẹp Trời", "Hẹn Em Cuối Tuần", "Thành Phố Tươi Vui", "Yêu Là Cứ Yêu"],
    },
}
GENRE_NAMES = list(GENRES)

# scene tags: night, rain, evening, day
CITIES = [
    {"city": "Tokyo", "country": "Nhật Bản", "query": "Tokyo street night neon", "scenes": ["night", "rain"]},
    {"city": "Seoul", "country": "Hàn Quốc", "query": "Seoul street night", "scenes": ["night", "evening"]},
    {"city": "Hong Kong", "country": "Trung Quốc", "query": "Hong Kong street night neon", "scenes": ["night", "rain"]},
    {"city": "Bangkok", "country": "Thái Lan", "query": "Bangkok street night traffic", "scenes": ["night"]},
    {"city": "TP. Hồ Chí Minh", "country": "Việt Nam", "query": "Ho Chi Minh city street night", "scenes": ["night", "day"]},
    {"city": "Hà Nội", "country": "Việt Nam", "query": "Hanoi old quarter street", "scenes": ["day", "evening", "rain"]},
    {"city": "New York", "country": "Mỹ", "query": "New York street times square", "scenes": ["night", "day"]},
    {"city": "Paris", "country": "Pháp", "query": "Paris street evening", "scenes": ["evening", "rain", "day"]},
    {"city": "London", "country": "Anh", "query": "London street rain", "scenes": ["rain", "evening"]},
    {"city": "Amsterdam", "country": "Hà Lan", "query": "Amsterdam canal street", "scenes": ["day", "evening"]},
    {"city": "Lisbon", "country": "Bồ Đào Nha", "query": "Lisbon street tram", "scenes": ["day", "evening"]},
    {"city": "Kyoto", "country": "Nhật Bản", "query": "Kyoto street evening", "scenes": ["evening", "rain"]},
    {"city": "Singapore", "country": "Singapore", "query": "Singapore street night city", "scenes": ["night"]},
    {"city": "Dubai", "country": "UAE", "query": "Dubai city night road", "scenes": ["night"]},
    {"city": "Shanghai", "country": "Trung Quốc", "query": "Shanghai street night", "scenes": ["night"]},
    {"city": "Barcelona", "country": "Tây Ban Nha", "query": "Barcelona street day", "scenes": ["day", "evening"]},
    {"city": "Venice", "country": "Ý", "query": "Venice canal street", "scenes": ["day", "evening"]},
    {"city": "Istanbul", "country": "Thổ Nhĩ Kỳ", "query": "Istanbul street evening", "scenes": ["evening", "day"]},
    {"city": "Los Angeles", "country": "Mỹ", "query": "Los Angeles street sunset", "scenes": ["evening", "day"]},
    {"city": "Taipei", "country": "Đài Loan", "query": "Taipei street night market", "scenes": ["night", "rain"]},
]


def palette_for(genre: str) -> list[str]:
    return GENRES.get(genre, GENRES["EDM"])["palette"]


def detect_genre(titles: list[str]) -> str:
    """Pick the genre whose keywords appear most often in titles (fallback when no view data)."""
    text = " ".join(titles).lower()
    scores = {name: sum(text.count(k) for k in g["keywords"]) for name, g in GENRES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "V-Pop"


# When one city runs out of distinct real footage, the montage continues in another city of the same
# country (display name, English name used for searching and tag matching). Catalog cities come first.
COUNTRY_CITIES = {
    "Nhật Bản": [("Tokyo", "Tokyo"), ("Kyoto", "Kyoto"), ("Osaka", "Osaka"), ("Yokohama", "Yokohama"), ("Fukuoka", "Fukuoka")],
    "Hàn Quốc": [("Seoul", "Seoul"), ("Busan", "Busan"), ("Incheon", "Incheon")],
    "Trung Quốc": [("Hong Kong", "Hong Kong"), ("Shanghai", "Shanghai"), ("Bắc Kinh", "Beijing"), ("Thâm Quyến", "Shenzhen"),
                   ("Quảng Châu", "Guangzhou"), ("Trùng Khánh", "Chongqing")],
    "Thái Lan": [("Bangkok", "Bangkok"), ("Chiang Mai", "Chiang Mai"), ("Pattaya", "Pattaya"), ("Phuket", "Phuket")],
    "Việt Nam": [("TP. Hồ Chí Minh", "Ho Chi Minh City"), ("Hà Nội", "Hanoi"), ("Đà Nẵng", "Da Nang"), ("Hội An", "Hoi An"),
                 ("Hải Phòng", "Hai Phong"), ("Huế", "Hue")],
    "Mỹ": [("New York", "New York"), ("Los Angeles", "Los Angeles"), ("Chicago", "Chicago"), ("San Francisco", "San Francisco"),
           ("Las Vegas", "Las Vegas"), ("Miami", "Miami")],
    "Pháp": [("Paris", "Paris"), ("Lyon", "Lyon"), ("Marseille", "Marseille"), ("Nice", "Nice")],
    "Anh": [("London", "London"), ("Manchester", "Manchester"), ("Liverpool", "Liverpool"), ("Edinburgh", "Edinburgh"),
            ("Birmingham", "Birmingham")],
    "Hà Lan": [("Amsterdam", "Amsterdam"), ("Rotterdam", "Rotterdam"), ("Utrecht", "Utrecht")],
    "Bồ Đào Nha": [("Lisbon", "Lisbon"), ("Porto", "Porto")],
    "Singapore": [("Singapore", "Singapore")],
    "UAE": [("Dubai", "Dubai"), ("Abu Dhabi", "Abu Dhabi")],
    "Tây Ban Nha": [("Barcelona", "Barcelona"), ("Madrid", "Madrid"), ("Seville", "Seville"), ("Valencia", "Valencia")],
    "Ý": [("Venice", "Venice"), ("Rome", "Rome"), ("Milan", "Milan"), ("Florence", "Florence"), ("Naples", "Naples")],
    "Thổ Nhĩ Kỳ": [("Istanbul", "Istanbul"), ("Ankara", "Ankara"), ("Izmir", "Izmir")],
    "Đài Loan": [("Taipei", "Taipei"), ("Kaohsiung", "Kaohsiung"), ("Taichung", "Taichung")],
}


def same_country_cities(city: str, country: str) -> list[tuple[str, str]]:
    """The brief's city first, then the other cities of its country (display, search name)."""
    others = COUNTRY_CITIES.get(country, [])
    first = next((c for c in others if c[0] == city), (city, city))
    return [first] + [c for c in others if c[0] != city]


def all_city_names() -> list[tuple[str, str]]:
    seen = {c["city"]: c["city"] for c in CITIES}
    for lst in COUNTRY_CITIES.values():
        for display, search in lst:
            seen.setdefault(display, search)
    return list(seen.items())


def pick_city(scene: str, used: set[str], rng: random.Random | None = None) -> dict:
    """Random city matching the scene, preferring ones not used yet."""
    rng = rng or random.Random()
    matching = [c for c in CITIES if scene in c["scenes"]] or CITIES
    fresh = [c for c in matching if c["city"] not in used] or [c for c in CITIES if c["city"] not in used] or CITIES
    return rng.choice(fresh)
