const ALBUM_DATES = {
  "D.E.R.F. at JamFest 2025-10-26": "2025-10-26",
  "D.E.R.F. на JamFest 2025-10-26": "2025-10-26",
  "D.E.R.F. beim JamFest 2025-10-26": "2025-10-26",
  "D.E.R.F. au JamFest 2025-10-26": "2025-10-26",
  "Underground Metal Fest III (2025-10-01)": "2025-10-01",
  "2025-07-13 ГаражСарай": "2025-07-13",
  "Money Honey Concert Hall 2024-12-15": "2024-12-15",
  "Концертный зал Money Honey 2024-12-15": "2024-12-15",
  "Konzerthalle Money Honey 2024-12-15": "2024-12-15",
  "Salle de concert Money Honey 2024-12-15": "2024-12-15",
  "Money Honey Concert Hall 2024-10-27": "2024-10-27",
  "Концертный зал Money Honey 2024-10-27": "2024-10-27",
  "Konzerthalle Money Honey 2024-10-27": "2024-10-27",
  "Salle de concert Money Honey 2024-10-27": "2024-10-27",
  "Musicians of D.E.R.F.": "2024-06-01",
  "Музыканты группы D.E.R.F.": "2024-06-01",
  "Musiker der Band D.E.R.F.": "2024-06-01",
  "Musiciens du groupe D.E.R.F.": "2024-06-01",
  "GarageSarai concert 25.05.2024": "2024-05-25",
  "Концерт ГаражСарай 25.05.2024": "2024-05-25",
  "Konzert GarageSarai 25.05.2024": "2024-05-25",
  "Concert GarageSarai 25.05.2024": "2024-05-25",
  "GarageSarai concert 01.02.2024": "2024-02-01",
  "Концерт ГаражСарай 01.02.2024": "2024-02-01",
  "Konzert GarageSarai 01.02.2024": "2024-02-01",
  "Concert GarageSarai 01.02.2024": "2024-02-01",
  "D.E.R.F. at Jamfest": "2024-10-27",
  "D.E.R.F. на Jamfest": "2024-10-27",
  "D.E.R.F. beim Jamfest": "2024-10-27",
  "D.E.R.F. au Jamfest": "2024-10-27",
};

const SOURCE_DATES = {
  457239017: "2024-01-09",
  457239019: "2024-01-16",
  457239021: "2024-01-16",
  457239023: "2024-01-27",
  457239028: "2024-05-14",
  457239045: "2024-05-14",
  457239050: "2024-05-16",
  457239052: "2024-05-17",
  457239054: "2024-05-19",
  457239056: "2024-05-29",
  457239078: "2024-06-01",
  457239079: "2024-06-01",
  457239080: "2024-06-01",
  457239081: "2024-06-01",
  457239123: "2024-06-01",
  457239156: "2024-06-01",
  457239157: "2024-10-03",
  457239160: "2024-11-19",
  457239161: "2024-11-19",
  457239162: "2024-11-19",
  457239163: "2024-11-19",
  457239164: "2024-11-19",
  457239165: "2024-11-19",
  457239166: "2024-11-19",
  457239167: "2024-11-19",
  457239168: "2024-11-19",
  457239169: "2024-11-19",
  457239255: "2024-11-27",
  457239256: "2024-11-27",
  457239257: "2024-11-27",
  457239258: "2024-11-27",
  457239277: "2025-07-01",
  457239278: "2025-07-06",
  457239279: "2025-07-06",
  457239280: "2025-07-06",
  457239283: "2025-07-08",
  457239285: "2025-07-10",
  457239287: "2025-07-11",
  457239289: "2025-07-11",
  457239290: "2025-07-11",
  457239291: "2025-07-12",
  457239292: "2025-07-12",
  457239297: "2025-07-15",
  457239304: "2025-07-25",
  457239308: "2025-08-22",
  457239309: "2025-08-22",
  457239314: "2025-08-26",
  457239315: "2025-08-26",
  457239316: "2025-08-26",
  457239317: "2025-08-26",
  457239318: "2025-08-26",
  457239361: "2025-09-03",
  457239362: "2025-09-03",
  457239363: "2025-09-03",
  457239364: "2025-09-03",
  457239365: "2025-09-03",
  457239366: "2025-09-03",
  457239367: "2025-09-03",
  457239368: "2025-09-03",
  457239369: "2025-09-03",
  457239371: "2025-09-15",
  457239372: "2025-09-15",
  457239374: "2025-09-30",
  457239446: "2025-10-25",
  457239481: "2025-12-03",
  457239482: "2025-12-04",
  457239483: "2025-12-04",
  457239484: "2026-01-06",
  457239485: "2026-01-06",
  457239486: "2026-01-06",
  457239487: "2026-01-06",
  457239488: "2026-03-16",
  457239489: "2026-03-24",
  457239490: "2026-03-25",
  457239491: "2026-03-25",
  457239494: "2026-03-31",
  457239495: "2026-03-31",
  457239496: "2026-03-31",
  457239497: "2026-03-31",
  457239498: "2026-03-31",
  457239499: "2026-03-31",
  457239500: "2026-03-31",
  457239501: "2026-03-31",
  457239502: "2026-04-02",
  457239503: "2026-04-07",
  457239505: "2026-06-17",
  457239506: "2026-06-21",
  457239507: "2026-06-21",
  457239508: "2026-07-19",
  457239510: "2026-08-16",
  457239511: "2026-09-06",
  457239512: "2026-09-08",
  457239513: "2026-09-14",
  457239515: "2026-09-19",
  457239518: "2026-09-27",
  457239523: "2026-10-01",
  457239524: "2026-10-03",
  457239527: "2026-10-05",
  457239530: "2026-10-08",
  457239532: "2026-10-10",
  457239534: "2026-10-11",
  457239536: "2026-10-13",
  457239538: "2026-10-15",
  457239540: "2026-10-17",
  457239542: "2026-10-23",
  457239546: "2026-12-18",
  456239026: "2024-02-01",
  456239027: "2024-02-01",
  456239057: "2024-10-27",
  456239152: "2026-01-03",
  456239164: "2026-03-26",
};

const DAY_MONTH_YEAR = /\b(\d{1,2})[./](\d{1,2})[./](20\d{2})\b/;
const YEAR_MONTH_DAY = /(20\d{2})[-./ ](\d{1,2})[-./ ](\d{1,2})/;

function isoDate(year, month, day) {
  const y = Number(year);
  const m = Number(month);
  const d = Number(day);
  if (m < 1 || m > 12 || d < 1 || d > 31) return null;
  return `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

function dateInText(text) {
  const value = String(text || "");
  const dayFirst = value.match(DAY_MONTH_YEAR);
  if (dayFirst) return isoDate(dayFirst[3], dayFirst[2], dayFirst[1]);
  const yearFirst = value.match(YEAR_MONTH_DAY);
  if (yearFirst) return isoDate(yearFirst[1], yearFirst[2], yearFirst[3]);
  return null;
}

export function mediaDate(item) {
  const sourceDate = SOURCE_DATES[String(item?.source_id || "")];
  if (sourceDate) return sourceDate;
  const albumDate = ALBUM_DATES[item?.title];
  if (albumDate) return albumDate;
  return dateInText(item?.title) || dateInText(item?.caption);
}

function sourceRank(item) {
  const numeric = Number(item?.source_id);
  return Number.isFinite(numeric) ? numeric : 0;
}

function albumTitle(item) {
  return item?.album_title || item?.title || item?.alt_text || "";
}

function albumDisplayTitle(item) {
  return item?.title || item?.album_title || item?.alt_text || "";
}

function albumGroup(item) {
  return { key: albumTitle(item), title: albumDisplayTitle(item) };
}

export function sortMedia(items = []) {
  return [...items].sort((left, right) => {
    const leftDate = mediaDate(left);
    const rightDate = mediaDate(right);
    if (leftDate && rightDate && leftDate !== rightDate) {
      return rightDate.localeCompare(leftDate);
    }
    if (leftDate && !rightDate) return -1;
    if (!leftDate && rightDate) return 1;
    const titleOrder = albumTitle(left).localeCompare(albumTitle(right), "ru");
    if (titleOrder) return titleOrder;
    return sourceRank(right) - sourceRank(left);
  });
}

export function groupMediaByAlbum(items = []) {
  const groups = [];
  const index = new Map();
  for (const item of items) {
    const { key, title } = albumGroup(item);
    const existing = index.get(key);
    if (existing) {
      existing.items.push(item);
      continue;
    }
    const next = { key, title, items: [item] };
    index.set(key, next);
    groups.push(next);
  }
  return groups;
}

export function albumChips(items = []) {
  const seen = new Set();
  const chips = [];
  for (const item of sortMedia(items)) {
    const album = albumGroup(item);
    if (!album.key || seen.has(album.key)) continue;
    seen.add(album.key);
    chips.push(album);
  }
  return chips;
}
