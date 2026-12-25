from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import json, os

VALID_USERNAME = "GoogleReviewTest"
VALID_PASSWORD = "TestPass123"

# ✅ الروابط الثلاثة المطلوبة (Mux HLS Test Streams)
STREAM_URLS = [
    "https://test-streams.mux.dev/x36xhzz/url_6/193039199_mp4_h264_aac_hq_7.m3u8",
    "https://test-streams.mux.dev/pts_shift/master.m3u8",
    "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8",
]

CHANNEL_NAMES = [
    "Test Stream 1 - Mux HLS HQ",
    "Test Stream 2 - PTS Shift",
    "Test Stream 3 - Mux HLS",
]


def make_xc_channel(idx, name, url):
    stream_id = idx + 1
    return {
        "num": stream_id,
        "name": name,
        "stream_type": "live",
        "stream_id": stream_id,
        "stream_icon": "",
        "epg_channel_id": "",
        "added": "1700000000",
        "category_id": "1",
        "custom_sid": "",
        "tv_archive": 0,
        "direct_source": url,
        "tv_archive_duration": 0,
    }


def make_xc_movie(idx, name, url):
    return {
        "num": idx + 1,
        "name": name,
        "stream_type": "movie",
        "stream_id": idx + 1,
        "stream_icon": "",
        "rating": "8.0",
        "rating_5based": 4.0,
        "added": "1700000000",
        "category_id": "1",
        "container_extension": "mp4",
        "custom_sid": "",
        "direct_source": url,
    }


def make_xc_series(idx, name):
    return {
        "num": idx + 1,
        "name": name,
        "series_id": idx + 1,
        "cover": "",
        "plot": "Test series for review",
        "cast": "",
        "director": "",
        "genre": "Test",
        "releaseDate": "2024-01-01",
        "last_modified": "1700000000",
        "rating": "8.0",
        "rating_5based": 4.0,
        "backdrop_path": [],
        "youtube_trailer": "",
        "episode_run_time": "30",
        "category_id": "1",
    }


LIVE_CHANNELS = [make_xc_channel(i, CHANNEL_NAMES[i], STREAM_URLS[i]) for i in range(3)]

VOD_MOVIES = [
    make_xc_movie(0, "Test Movie 1 - Big Buck Bunny",
                  "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4"),
    make_xc_movie(1, "Test Movie 2 - Sintel",
                  "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/Sintel.mp4"),
]

SERIES_LIST = [
    make_xc_series(0, "Test Series 1"),
]


class XtreamMockHandler(BaseHTTPRequestHandler):
    def send_json(self, obj, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())

    def check_auth(self, params):
        user = params.get("username", [""])[0]
        pwd = params.get("password", [""])[0]
        return user == VALID_USERNAME and pwd == VALID_PASSWORD

    def handle_stream_redirect(self, parsed):
        """
        معالجة مسارات البث:
        /live/{username}/{password}/{stream_id}.{ext}  → 302 إلى Mux HLS
        /movie/{username}/{password}/{stream_id}.{ext} → 302 إلى MP4
        """
        path_parts = parsed.path.strip("/").split("/")

        # ===== مسار /live/ =====
        if len(path_parts) >= 4 and path_parts[0] == "live":
            username = path_parts[1]
            password = path_parts[2]
            stream_file = path_parts[3]

            if username != VALID_USERNAME or password != VALID_PASSWORD:
                self.send_response(401)
                self.end_headers()
                self.wfile.write(b"Unauthorized")
                return True

            stream_id_str = stream_file.split(".")[0]
            try:
                stream_id = int(stream_id_str) - 1
            except:
                stream_id = 0

            if 0 <= stream_id < len(STREAM_URLS):
                target_url = STREAM_URLS[stream_id]
            else:
                target_url = STREAM_URLS[0]

            self.send_response(302)
            self.send_header("Location", target_url)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            return True

        # ===== مسار /movie/ =====
        if len(path_parts) >= 4 and path_parts[0] == "movie":
            username = path_parts[1]
            password = path_parts[2]
            stream_file = path_parts[3]

            if username != VALID_USERNAME or password != VALID_PASSWORD:
                self.send_response(401)
                self.end_headers()
                self.wfile.write(b"Unauthorized")
                return True

            stream_id_str = stream_file.split(".")[0]
            try:
                stream_id = int(stream_id_str) - 1
            except:
                stream_id = 0

            movie_urls = [
                "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
                "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/Sintel.mp4",
            ]
            if 0 <= stream_id < len(movie_urls):
                target_url = movie_urls[stream_id]
            else:
                target_url = movie_urls[0]

            self.send_response(302)
            self.send_header("Location", target_url)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            return True

        # ===== مسار /series/ (اختياري) =====
        if len(path_parts) >= 4 and path_parts[0] == "series":
            username = path_parts[1]
            password = path_parts[2]

            if username != VALID_USERNAME or password != VALID_PASSWORD:
                self.send_response(401)
                self.end_headers()
                self.wfile.write(b"Unauthorized")
                return True

            self.send_response(302)
            self.send_header("Location", STREAM_URLS[0])
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            return True

        return False

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        action = params.get("action", [""])[0]

        # ✅ أولاً: تحقق من مسارات البث (/live/, /movie/, /series/)
        if self.handle_stream_redirect(parsed):
            return

        # التحقق من المصادقة لـ player_api.php
        if not self.check_auth(params):
            self.send_json({"user_info": {"auth": 0, "status": "Disabled"}}, 401)
            return

        # 1. تسجيل الدخول
        if action == "":
            self.send_json({
                "user_info": {
                    "username": VALID_USERNAME,
                    "password": VALID_PASSWORD,
                    "message": "Welcome to Xtream Mock",
                    "auth": 1,
                    "status": "Active",
                    "exp_date": "1893456000",
                    "is_trial": "0",
                    "active_cons": "0",
                    "created_at": "1700000000",
                    "max_connections": "1",
                    "allowed_output_formats": ["m3u8", "ts"],
                },
                "server_info": {
                    "url": parsed.hostname or "xtreammockhandler.onrender.com",
                    "port": "443",
                    "https": "1",
                    "server_protocol": "https",
                    "rtmp_port": "1935",
                    "timezone": "UTC",
                    "timestamp_now": 1700000000,
                    "time_now": "2026-12-26 00:00:00",
                },
            })

        # 2. تصنيفات Live
        elif action == "get_live_categories":
            self.send_json([
                {"category_id": "1", "category_name": "Test Live", "parent_id": 0}
            ])

        # 3. قنوات Live
        elif action == "get_live_streams":
            self.send_json(LIVE_CHANNELS)

        # 4. تصنيفات VOD
        elif action == "get_vod_categories":
            self.send_json([
                {"category_id": "1", "category_name": "Test Movies", "parent_id": 0}
            ])

        # 5. أفلام VOD
        elif action == "get_vod_streams":
            self.send_json(VOD_MOVIES)

        # 6. تصنيفات Series
        elif action == "get_series_categories":
            self.send_json([
                {"category_id": "1", "category_name": "Test Series", "parent_id": 0}
            ])

        # 7. مسلسلات
        elif action == "get_series":
            self.send_json(SERIES_LIST)

        # 8. EPG مختصر
        elif action == "get_short_epg":
            self.send_json({"epg_listings": []})

        # 9. رابط البث (live)
        elif action == "get_live_stream_url":
            stream_id = params.get("stream_id", ["1"])[0]
            try:
                idx = int(stream_id) - 1
            except:
                idx = 0
            if 0 <= idx < len(STREAM_URLS):
                url = STREAM_URLS[idx]
            else:
                url = STREAM_URLS[0]
            self.send_json({"url": url})

        # 10. أي إجراء آخر
        else:
            self.send_json([])

    def log_message(self, format, *args):
        pass


port = int(os.environ.get("PORT", 8000))
HTTPServer(("0.0.0.0", port), XtreamMockHandler).serve_forever()
