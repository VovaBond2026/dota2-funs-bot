"""Print the raw metrics Buffer returns for the bot's posts (debug helper)."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from buffer import POSTED, ROOT, Buffer  # noqa: E402
from twitch import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"))
b = Buffer(os.environ.get("BUFFER_API_KEY"))
with open(POSTED, encoding="utf-8") as f:
    posted = json.load(f)
q = """query($id: PostId!) { post(input: {id: $id}) {
         id status sentAt metricsUpdatedAt metrics { type name value unit } } }"""
for e in posted.values():
    for service, p in e["posts"].items():
        try:
            print(service, json.dumps(b.gql(q, {"id": p["post_id"]})["post"], ensure_ascii=False))
        except RuntimeError as err:
            print(service, "ERROR", str(err)[:300])
