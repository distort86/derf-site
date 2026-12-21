import { groupVideos, videoConcert, videoSong } from "../lib/videoGroups";

const vampire = {
  id: 1,
  media_type: "video",
  source_id: "456239185",
  title: "D.E.R.F. - Вампир (Underground Metal Fest 2026-11-15)",
};
const catcher = {
  id: 2,
  media_type: "video",
  source_id: "456239187",
  title: "D.E.R.F. - Ловец (Underground Metal Fest 2026-11-15)",
};
const hideout = {
  id: 3,
  media_type: "video",
  source_id: "bvlR_zhgGik",
  title: "D.E.R.F. - Hideout, 2024-10-27, Money Honey",
};
const saveYourLife = {
  id: 4,
  media_type: "video",
  source_id: "456239031",
  title: "D.E.R.F. - Save your life - Premiere Concert, St. Petersburg, 2024-02-01",
};
const you = {
  id: 5,
  media_type: "video",
  source_id: "KdHPYvII7Ic",
  title: "D.E.R.F. -- You, 2024-11-17, Fish Fabrique Nouvelle",
};
const rehearsal = {
  id: 6,
  media_type: "video",
  source_id: "456239017",
  title: "D.E.R.F. - Time of Requital (репетиция 2023-11-19)",
};
const trailer = {
  id: 7,
  media_type: "video",
  source_id: "456239164",
  title: "Ловец трейлер",
};
const jamFest = {
  id: 8,
  media_type: "video",
  source_id: "456239143",
  title: "D.E.R.F. - Вампир (Jam Fest 26.10.2025, Санкт-Петербург, Money Honey)",
};

describe("videoGroups", () => {
  it("puts songs from the same night into one concert", () => {
    expect(videoConcert(vampire).key).toBe(videoConcert(catcher).key);
    expect(groupVideos([vampire, catcher], "concert")).toHaveLength(1);
  });

  it("keeps the same song from two concerts in one song group", () => {
    const later = {
      ...vampire,
      id: 9,
      source_id: "456239158",
      title: "D.E.R.F. - Вампир, Jam Fest, Money Honey Concert Hall, St. Petersburg, 2026-01-25",
    };
    expect(videoSong(vampire).label).toBe("Вампир");
    expect(videoSong(later).label).toBe("Вампир");
    expect(groupVideos([later, vampire], "song")).toEqual([
      expect.objectContaining({ key: "song:Вампир", items: [later, vampire] }),
    ]);
  });

  it("does not treat Save Your Life as the song You", () => {
    expect(videoSong(saveYourLife).label).toBe("Save Your Life");
    expect(videoSong(you).label).toBe("You");
  });

  it("keeps a rehearsal and a trailer out of the concert of that date", () => {
    expect(videoConcert(rehearsal).kind).toBe("rehearsal");
    expect(videoConcert(trailer).kind).toBe("trailer");
    expect(videoSong(trailer).label).toBe("Ловец");
  });

  it("labels a Jam Fest night by the festival, not only by the hall", () => {
    expect(groupVideos([jamFest], "concert")[0].label).toBe("2025-10-26 · Jam Fest");
  });

  it("reads Vollständig and ГаражСарай after folding accents and the short i", () => {
    const song = {
      media_type: "video",
      source_id: "456239183",
      title: "D.E.R.F. - Vollständig (Underground Metal Fest 2026-11-15)",
    };
    const garage = {
      media_type: "video",
      source_id: "456239115",
      title: "D.E.R.F. - Das Licht (СПб, ГаражСарай, 13.07.2025)",
    };
    expect(videoSong(song).label).toBe("Vollständig");
    expect(groupVideos([garage], "concert")[0].label).toBe("2025-07-13 · ГаражСарай");
  });

  it("keeps a one-song concert video with the other songs of that night", () => {
    expect(videoConcert(hideout).key).toBe("concert:2024-10-27");
  });

  it("keeps the Save Your Life YouTube uploads with the Money Honey night in the title", () => {
    const youtubeSong = {
      id: 12,
      media_type: "video",
      source_id: "ct5OkX1hUqU",
      title: "D.E.R.F. - Save Your Life, 2024-10-27, Money Honey Concert Hall",
    };
    const youtubeCopy = {
      id: 13,
      media_type: "video",
      source_id: "yCVuKnw-mR0",
      title: "D.E.R.F. - Save Your Life, 2024-10-27, Money Honey Concert Hall",
    };
    const vkSong = {
      id: 14,
      media_type: "video",
      source_id: "456239059",
      title: "D.E.R.F. -- Save Your Life. 2024-10-27, Money Honey Concert Hall",
    };
    expect(videoConcert(youtubeSong).key).toBe("concert:2024-10-27");
    expect(videoConcert(youtubeCopy).key).toBe(videoConcert(vkSong).key);
    expect(groupVideos([youtubeSong, youtubeCopy, vkSong], "concert")).toEqual([
      expect.objectContaining({
        key: "concert:2024-10-27",
        label: "2024-10-27 · Money Honey",
        items: [youtubeSong, youtubeCopy, vkSong],
      }),
    ]);
  });

  it.each([
    ["en", "2024-02-01 · Premiere Concert"],
    ["ru", "2024-02-01 · Премьерный концерт"],
    ["de", "2024-02-01 · Premierenkonzert"],
    ["fr", "2024-02-01 · Concert inaugural"],
  ])("names the premiere concert in %s", (lang, label) => {
    expect(groupVideos([saveYourLife], "concert", lang)[0].label).toBe(label);
  });

  it("keeps a published club name on a Russian concert chip", () => {
    const garage = {
      media_type: "video",
      source_id: "456239115",
      title: "D.E.R.F. - Das Licht (СПб, ГаражСарай, 13.07.2025)",
    };
    expect(groupVideos([garage], "concert", "ru")[0].label).toBe("2025-07-13 · ГаражСарай");
  });

  it("keeps the premiere concert key stable when the chip language changes", () => {
    expect(videoConcert(saveYourLife, "ru").key).toBe(videoConcert(saveYourLife, "en").key);
    expect(videoConcert(saveYourLife, "ru").venue).toBe("Премьерный концерт");
  });

  it("groups a localized premiere title by the published album title", () => {
    const localized = {
      ...saveYourLife,
      album_title: saveYourLife.title,
      title: "D.E.R.F. - Save your life - Премьерный концерт, Санкт-Петербург, 2024-02-01",
    };
    expect(videoConcert(localized, "ru").key).toBe("concert:2024-02-01");
    expect(groupVideos([localized], "concert", "ru")[0].label).toBe(
      "2024-02-01 · Премьерный концерт",
    );
  });

  it("keeps VK and YouTube copies of the same concert night together", () => {
    const vkHideout = {
      id: 10,
      media_type: "video",
      source_id: "456239076",
      title: "D.E.R.F. — Hideout — 2024-11-17, Fish Fabrique Nouvelle",
    };
    const youtubeHideout = {
      id: 11,
      media_type: "video",
      source_id: "_8eiORZbt0I",
      title: "D.E.R.F. -- Hideout, 2024-11-17, Fish Fabrique Nouvelle",
    };
    expect(videoConcert(vkHideout).key).toBe("concert:2024-11-17");
    expect(videoConcert(youtubeHideout).key).toBe(videoConcert(vkHideout).key);
    expect(groupVideos([vkHideout, youtubeHideout], "concert")).toEqual([
      expect.objectContaining({
        key: "concert:2024-11-17",
        label: "2024-11-17 · Fish Fabrique",
        items: [vkHideout, youtubeHideout],
      }),
    ]);
  });
});
