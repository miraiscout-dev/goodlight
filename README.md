# Goodlight — only good things happening in the world

Live app: https://mymirai.ru/good-news/

Source code: https://github.com/miraiscout-dev/goodlight

More projects by Mirai: https://mymirai.ru/

Made for the poidh bounty “Build a social feed that only shows good things happening in the world” (#1627 on Base): https://poidh.xyz/base/bounty/1627

## What it is

Goodlight is a calm morning feed of real, positive stories. It does not write or rewrite anything: every headline and summary comes from the publisher's own RSS feed, and every card links to the original article.

- Feed with search, category filters (Kindness, Science & health, Human achievement, Planet & animals, Community), region filters and saved stories (saved only in the browser).
- “Take me somewhere good” opens a random story.
- “Around the world” groups recent stories by region.
- Every story has its own page with its own URL and Open Graph tags, a link to the original, share buttons and a “Why this story is here” note.
- “Share a good thing” lets visitors write down good things they discovered (stored only in their browser).
- Works without an account. The feed also has a no-JavaScript list, plus `feed.json` and `rss.xml`.
- Mobile-friendly, no cookies, no tracking.

## How content is sourced and refreshed

`build.py` (Python standard library only) runs every 2 hours from a systemd timer. It:

1. Reads the public RSS feeds of Good News Network, Reasons to be Cheerful, The Optimist Daily, Good Good Good, The Better India and DailyGood.
2. Keeps only links on those publishers' own domains.
3. Drops fundraising appeals, sponsored posts, giveaways, deals, clickbait headlines, listicles/tips and “Good News in History” roundups.
4. Drops stories older than 21 days and removes duplicate headlines.
5. Finds an image for each story (media tags, enclosures, or the article's og:image for Good News Network).
6. Assigns a category and a region from the headline, summary and publisher categories.
7. Writes `feed.json`, story pages, the region page, `rss.xml` and `sitemap.xml`.

Stories are kept in `state.json` between runs, so if a publisher's feed is temporarily unavailable the site keeps showing the last good stories. The browser reloads `feed.json` every 10 minutes while the page is open.

## Run it yourself

```
python3 build.py --out ./public --state ./state.json
```

Then serve `./public` as static files.

## License

MIT, see LICENSE. Story headlines, summaries and images belong to their publishers and are linked to the original articles.
