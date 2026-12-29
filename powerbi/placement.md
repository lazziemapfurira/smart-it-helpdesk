# Placing the visuals

All numbers are pixels on a **1280 x 720** page. Set them in **Format > General > Properties**.

## Set up each page

1. With nothing selected, open **Format page > Canvas settings**. Set the type to **16:9**, or **Custom** with 1280 x 720.
2. Open **Canvas background**, add the page's PNG, set **Image fit** to **Fit** and **Transparency** to **0%**.
3. Go to **View > Themes > Browse for themes** and pick `musasa-ridge-theme.json` (once per report).
4. The titles are part of the picture, so turn each visual's own title, background and slicer header off if they still show.
5. Add alt text to every visual, because screen readers cannot read text in a picture.

## Overview

| Visual | X | Y | Width | Height |
|---|---|---|---|---|
| Card: Tickets logged | 86 | 146 | 162 | 54 |
| Card: Open backlog | 336 | 146 | 162 | 54 |
| Card: Resolution targets met % | 586 | 146 | 162 | 54 |
| Card: Response targets met % | 836 | 146 | 162 | 54 |
| Card: Median resolution hours | 1086 | 146 | 162 | 54 |
| Column chart: Tickets logged by month | 36 | 276 | 484 | 380 |
| Line chart: Average daily backlog | 560 | 276 | 484 | 380 |
| Slicer: Team | 1084 | 310 | 160 | 160 |
| Slicer: Priority | 1084 | 498 | 160 | 158 |

Turn off the card's category label. Use **Vertical list** for both slicers. In **Format > Edit interactions**, stop the priority slicer from filtering the backlog line; the picture already says it does not apply.

## Teams

| Visual | X | Y | Width | Height |
|---|---|---|---|---|
| Bar chart: Tickets per technician | 36 | 164 | 376 | 240 |
| Bar chart: Resolution targets met % | 452 | 164 | 376 | 240 |
| Line chart: Average daily backlog, team as legend | 868 | 164 | 376 | 240 |
| Table: team performance | 36 | 480 | 1208 | 176 |

## Problems

| Visual | X | Y | Width | Height |
|---|---|---|---|---|
| Bar chart: Tickets logged by category | 36 | 164 | 400 | 208 |
| Bar chart: Repeat tickets, Top 5 | 36 | 448 | 400 | 208 |
| Matrix: weekday by hour | 476 | 164 | 768 | 264 |
| Column chart: Tickets per working day | 476 | 504 | 768 | 152 |

Turn off the matrix subtotals so the hours fit. For the colour scale, use `#E8F0ED` for the lowest value and `#00806B` for the highest, with white text on the dark cells if needed.

## Make the page buttons work

The Overview, Teams and Problems buttons are only pictures. On each page, add three **Insert > Buttons > Blank** buttons over them, 108 wide and 36 high, at Y 28 and X 912, 1030 and 1148. Set each one's **Action** to **Page navigation** and choose its page. In Power BI Desktop, hold Ctrl while clicking to test them.

The footer shows your name, not the data note. Keep the build guide's text box, "Generated data for a fictional company, to 30 November 2026", on the Overview page. It fits in the footer at X 440, Y 676, width 400, height 28, in a light colour.
