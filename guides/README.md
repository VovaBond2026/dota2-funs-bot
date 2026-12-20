# Пайплайн відео-гайдів по героях

Вертикальний гайд 1080×1920, 30 fps: Python готує дані, арт і звук, Remotion малює анімовану інфографіку.
Усі тексти й числа героя лежать в одному файлі: `heroes/<герой>/guide.json`.

## Один раз
- Node LTS, ffmpeg, Python 3.12
- `pip install faster-whisper numpy scipy pillow realesrgan-ncnn-py`
- `cd guides/remotion && npm install && npx remotion browser ensure`
- шрифти Unbounded і Montserrat (variable TTF, Google Fonts) у `remotion/public/fonts/`

## Новий герой (приклад: `bex`)
1. `python guides/fetch_hero.py bex` — дані dota2.com + OpenDota, прев'ю скілів, рендер.
2. `heroes/bex/config.json` — предмети, герої, вирізки з прев'ю (`cx`, `cy` — де дія в кадрі).
3. `python guides/prep_assets.py bex`, потім `python guides/upscale_icons.py bex`
   (іконки предметів Valve лише 88×64, без апскейлу вони розмиті).
4. `heroes/bex/voice.txt` — текст. Озвучка: сайт ElevenLabs, голос Oleg, Eleven v4.
   Текст вставляти **одним абзацом**: з порожніми рядками сайт озвучує лише перший.
   Український текст ~1200 символів = ~85 с.
5. `python guides/align_voice.py bex out/guides/bex/voice_raw.mp3 1.04` — друкує час кожного слова.
6. `heroes/bex/guide.json` — сцени; усі `at` / `from` у секундах голосу з кроку 5, `pauses` — вставлена тиша.
7. `python guides/build_audio.py bex` — музика та ефекти під ті самі мітки (все синтезовано, без чужих треків).
8. `python guides/render.py bex --stills 1 5 12` + `python guides/sheet.py out/guides/bex/stills sheet.png` — перевірка кадрів.
9. `python guides/render.py bex` → `out/guides/bex/bex_guide.mp4`. Впало посередині — `--resume`.

## Типи сцен (`remotion/src/scenes.tsx`)
`hook` гачок зі статистикою · `gauge` шкала механіки · `combo` скіли + смуга стаків · `ult` · `skills` прокачка по рівнях ·
`talents` дерево талантів · `roles` вінрейт по позиціях · `build` предмет на пів екрана → слот + сума золота ·
`counters` · `cta` · `ranges` далекомір (дистанції на одній шкалі + факти)

Будь-якій сцені можна дати `"bgClip": "<кліп>"` — приглушене відео з матчу на весь фон.
Кліпи з назвою `m_...` (реальні матчі) отримують у кадрі підпис джерела з поля `"credit"` у guide.json.
Вставки з YouTube: `yt-dlp` з `--js-runtimes node:...`; береться легка копія для вибору моментів,
потім лише потрібні шматки в 1080p через `--download-sections` (`out/guides/<герой>/yt/`, src у config: `../yt/...`).

## Теми оформлення (щоб гайди не були однакові)
`"theme"` у guide.json; без неї — схвалений вигляд Bex & Bogg.
- `colors` — будь-які кольори палітри (`lib.tsx`, BASE): акцент `acid`, тло `bg`/`glow1`/`glow2`, картки `goodA`/`goodB` тощо.
- `title`: `pop` (Bex) · `slash` (лезо, PA) · `hud` (друк між скобами прицілу, Sniper)
- `wipe` (перехід): `slime` · `blade` (діагональний удар) · `scope` (діафрагма прицілу)
- `itemIn` (поява предмета): `spin` · `blink` (шлейф копій) · `lockon` (захоплення ціллю)
- `backdrop`: `auto` (частинки + мотив героя) · `scope` (сітка, далекомір)
- `radius` (1 = заокруглено, 0.12 = гострі кути), шрифти `head` / `body` / `mono`
  (Unbounded, Montserrat, Russo One, Oswald, JetBrains Mono — лежать у `remotion/public/fonts/`).
Готові теми: `heroes/phantom_assassin`, `heroes/sniper`. Новому герою — нова комбінація або новий варіант.

Зони безпеки: верхні 150 px і нижні ~320 px займає інтерфейс TikTok — важливе туди не ставити.
