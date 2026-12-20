# Відео-гайди по героях (патч 7.42a)

Вертикальні відео 1080×1920 для TikTok / Instagram, українська озвучка (ElevenLabs, голос Oleg).
Усі файли лежать у релізі: https://github.com/VovaBond2026/dota2-funs-bot/releases/tag/hero-guides

| Герой | Тривалість | Статус | Скачати |
|---|---|---|---|
| Пудж | 58 с | опубліковано ботом 2026-12-15 (TikTok + Instagram) | [pudge_guide.mp4](https://github.com/VovaBond2026/dota2-funs-bot/releases/download/hero-guides/pudge_guide.mp4) |
| Абаддон (поз. 3 і 5, по 3 збірки) | 85 с | опубліковано ботом 2026-12-17 (TikTok + Instagram) | [abaddon_guide.mp4](https://github.com/VovaBond2026/dota2-funs-bot/releases/download/hero-guides/abaddon_guide.mp4) |
| Wraith King (поз. 3 і 1, по 3 збірки) | 75 с | опубліковано ботом 2026-12-18 (TikTok + Instagram) | [wraith_king_guide.mp4](https://github.com/VovaBond2026/dota2-funs-bot/releases/download/hero-guides/wraith_king_guide.mp4) |
| Bex & Bogg (саппорт — 3 збірки, мід — 2; дерево талантів, комбо, прокачка) | 89 с | опубліковано ботом 2026-12-17 (TikTok + Instagram) | [bex_guide.mp4](https://github.com/VovaBond2026/dota2-funs-bot/releases/download/hero-guides/bex_guide.mp4) |
| Windranger (поз. 4 — 3 збірки, мід — 2; таланти, комбо, прокачка) | 93 с | заплановано ботом на 19.12.2026 13:00 (TikTok + Instagram) | [windranger_guide.mp4](https://github.com/VovaBond2026/dota2-funs-bot/releases/download/hero-guides/windranger_guide.mp4) |
| Phantom Assassin (керрі — 4 збірки; крит, комбо, прокачка, таланти, вінрейт від таймінгу Бетлфурі) | 89 с | опубліковано ботом 2026-12-20 (Zernio, TikTok + Instagram) | [phantom_assassin_guide.mp4](https://github.com/VovaBond2026/dota2-funs-bot/releases/download/hero-guides/phantom_assassin_guide.mp4) |
| Sniper (мід; дизайн «HUD прицілу», далекомір, таланти, збірки, вставки з матчу) | 47 с | готове, не опубліковане | [sniper_guide.mp4](https://github.com/VovaBond2026/dota2-funs-bot/releases/download/hero-guides/sniper_guide.mp4) |

## Як опублікувати через бота
GitHub → Actions → **publish a ready video** → Run workflow:
tag `hero-guides`, asset — ім'я файлу, id — будь-який унікальний (напр. `guide-abaddon-742a`), caption українською.
Або з терміналу:

```
gh workflow run publish_video.yml -f tag=hero-guides -f asset=abaddon_guide.mp4 -f id=guide-abaddon-742a -f "seo=Абаддон гайд Dota 2 патч 7.42a: позиції 3 і 5, збірки" -f "caption=Трійка чи п'ятірка — на якій позиції граєш Абаддона?" -f "tags=#dota2 #дота2 #abaddon #абаддон"
```

## Джерела
- Дані героїв і патчу: dota2.com datafeed (7.42 / 7.42a), OpenDota API, DotaCoach (гайди Torte de Lini, MOUZ), esports.ru, Dota2ProTracker (сніпети пошуку).
- Ігрові кадри: офіційні прев'ю скілів, рендери героїв та іконки з CDN Valve (dota2.com);
  фрагменти геймплею з YouTube-каналу «Dota 2 Gameplay»: youtu.be/t9w60MqkTSI (Абаддон), youtu.be/AL6K0re85fQ (Wraith King).
- Музика і звукові ефекти згенеровані програмно (власні), без чужих треків.
- Bex & Bogg (зріз 16.12.2026): таланти, позиції, контрпіки й збірки — dotacoach.gg (MOUZ Guides, 7.42a); частка матчів і вінрейт по днях — OpenDota; таймінги предметів — spectral.gg (Immortal).
- Windranger (зріз 18.12.2026): позиції й збірки — dotacoach.gg (Torte de Lini, 7.42a), Dota2ProTracker (pos 4); таланти — dota2protips (STRATZ); вінрейт по днях і контрпіки — OpenDota.
- Phantom Assassin (зріз 20.12.2026): позиції, таланти, збірки й контрпіки — dotacoach.gg (Torte de Lini, MOUZ, 7.42a); частка матчів, вінрейт по днях і вінрейт від таймінгу предметів — OpenDota.
- Sniper (зріз 20.12.2026): позиції, таланти, збірки й контрпіки — dotacoach.gg (7.42a); частка матчів і вінрейт за рангом — OpenDota; вставки з матчу — YouTube-канал «Dota 2 Gameplay», youtu.be/ieM7-TiCrVY (підпис у кадрі).

## Як зробити новий гайд
Пайплайн з анімованою інфографікою лежить у `guides/`, інструкція — `guides/README.md`.
