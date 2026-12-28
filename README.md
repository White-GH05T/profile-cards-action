# Self-Hosted Profile Cards

**Self-hosted GitHub profile stat cards.** Your activity, streak and top languages, generated as SVG files inside your own repo by a GitHub Action. No Vercel deployment, no third-party server, no rate limits, nothing that breaks when someone else's free service goes down.

<p align="center">
  <img src="examples/bento-dark/activity.svg" width="100%" alt="Activity card, bento-dark theme" />
</p>
<p align="center">
  <img src="examples/bento-dark/streak.svg" width="49%" alt="Streak card, bento-dark theme" />
  <img src="examples/bento-dark/languages.svg" width="49%" alt="Languages card, bento-dark theme" />
</p>

<sub>Examples use sample data.</sub>

## Why

Popular stat-card services run on shared free hosting. When they hit rate limits or get paused, every profile that uses them shows a broken image. This action builds the same kind of cards on GitHub's own runners, on a schedule, and keeps them in your repo. Your README just points at a file.

## Quick start

1. In your profile repo (`<username>/<username>`), create `.github/workflows/profile-cards.yml`:

```yaml
name: Profile cards

on:
  schedule:
    - cron: "17 2 * * *"   # once a day
  workflow_dispatch:        # run it by hand from the Actions tab

permissions:
  contents: write

jobs:
  cards:
    runs-on: ubuntu-latest
    steps:
      - uses: White-GH05T/profile-cards-action@v1
        with:
          theme: bento-dark
          output_dir: dist

      - name: Publish the cards to the "cards" branch
        uses: crazy-max/ghaction-github-pages@v4
        with:
          target_branch: cards
          build_dir: dist
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

2. Go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, and save.
3. Open the **Actions** tab, pick **Profile cards** and click **Run workflow** once.
4. Add the cards to your `README.md` (replace `<username>`):

```html
<img src="https://raw.githubusercontent.com/<username>/<username>/cards/activity.svg" width="100%" />
<img src="https://raw.githubusercontent.com/<username>/<username>/cards/streak.svg" width="49%" />
<img src="https://raw.githubusercontent.com/<username>/<username>/cards/languages.svg" width="49%" />
```

The cards then refresh every day on their own.

## Inputs

| Input | Default | Description |
|---|---|---|
| `username` | repo owner | GitHub user to build cards for |
| `token` | `github.token` | Token for the GraphQL API. The built-in token is enough for public data |
| `cards` | `activity,streak,languages` | Which cards to build, comma-separated |
| `theme` | `bento-dark` | `bento-dark`, `bento-light` or `glass` |
| `output_dir` | `profile-cards` | Folder the SVG files are written to |

## Cards

| Card | File | Shows |
|---|---|---|
| Activity | `activity.svg` | Contributions in the last year, private contributions, active days, current streak, and a 12-month bar chart |
| Streak | `streak.svg` | Current and longest streak in days |
| Languages | `languages.svg` | Top 6 languages across your public, non-fork repositories |

## Themes

| `bento-dark` | `bento-light` | `glass` |
|---|---|---|
| <img src="examples/bento-dark/streak.svg" width="260" /> | <img src="examples/bento-light/streak.svg" width="260" /> | <img src="examples/glass/streak.svg" width="260" /> |

Want the card to follow the viewer's GitHub theme? Build both bento themes into separate folders and use a `<picture>` tag:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/<username>/<username>/cards/dark/activity.svg" />
  <img src="https://raw.githubusercontent.com/<username>/<username>/cards/light/activity.svg" width="100%" />
</picture>
```

## Private contributions

Private contributions are counted when **Include private contributions on my profile** is turned on in your contribution settings. GitHub reports them as a total only, so no private repository names ever appear on a card. The languages card reads public repositories only.

## Limits

- Streaks are counted within the last year of the contribution calendar, so a streak that started more than a year ago shows as at most one year.
- Commits only count if they are authored with an email linked to your GitHub account.

## Development

The generator is a single Python file with no dependencies.

```bash
python3 -m unittest discover -s tests -v

# render the examples from sample data
SAMPLE_JSON=examples/sample.json THEME=glass OUTPUT_DIR=out python3 src/cards.py
```

## License

[MIT](LICENSE) © 2026 Abdul Rahman M
