import { albumChips, groupMediaByAlbum, mediaDate, sortMedia } from "../lib/mediaOrder";

describe("sortMedia", () => {
  it("puts the newest dated item first, including day-month-year titles", () => {
    const sorted = sortMedia([
      { id: 1, media_type: "video", title: "Live 2024-02-01", source_id: "1" },
      { id: 2, media_type: "photo", title: "Концерт ГаражСарай 01.02.2024", source_id: "10" },
      { id: 3, media_type: "video", title: "Страсть Фест 21.08.2026", source_id: "30" },
      {
        id: 4,
        media_type: "photo",
        title: "D.E.R.F. at Jamfest",
        source_id: "bg",
        is_featured: true,
      },
      { id: 5, media_type: "photo", title: "Афиши", source_id: "457239546" },
    ]);
    expect(sorted.map((item) => item.id)).toEqual([5, 3, 4, 2, 1]);
  });

  it("reads a spaced year-month-day title", () => {
    expect(mediaDate({ title: "Fish Fabrique, 2024 11 17" })).toBe("2024-11-17");
  });

  it("dates the Save Your Life YouTube uploads from the concert date in the title", () => {
    expect(
      mediaDate({
        source_id: "ct5OkX1hUqU",
        title: "D.E.R.F. - Save Your Life, 2024-10-27, Money Honey Concert Hall",
      }),
    ).toBe("2024-10-27");
    expect(
      mediaDate({
        source_id: "yCVuKnw-mR0",
        title: "D.E.R.F. - Save Your Life, 2024-10-27, Money Honey Concert Hall",
      }),
    ).toBe("2024-10-27");
  });

  it("keeps album dates after the title follows the page language", () => {
    expect(mediaDate({ title: "Musicians of D.E.R.F." })).toBe("2024-06-01");
    expect(mediaDate({ title: "Музыканты группы D.E.R.F." })).toBe("2024-06-01");
    expect(mediaDate({ title: "Musiker der Band D.E.R.F." })).toBe("2024-06-01");
    expect(mediaDate({ title: "Musiciens du groupe D.E.R.F." })).toBe("2024-06-01");
    expect(mediaDate({ title: "D.E.R.F. at Jamfest" })).toBe("2024-10-27");
    expect(mediaDate({ title: "D.E.R.F. на Jamfest" })).toBe("2024-10-27");
    expect(mediaDate({ title: "D.E.R.F. beim Jamfest" })).toBe("2024-10-27");
    expect(mediaDate({ title: "D.E.R.F. au Jamfest" })).toBe("2024-10-27");
    expect(mediaDate({ title: "GarageSarai concert 01.02.2024" })).toBe("2024-02-01");
    expect(mediaDate({ title: "Концертный зал Money Honey 2024-10-27" })).toBe("2024-10-27");
    expect(mediaDate({ title: "2025-07-13 ГаражСарай" })).toBe("2025-07-13");
  });

  it("lists each album once, newest album first", () => {
    expect(
      albumChips([
        { title: "Концерт ГаражСарай 01.02.2024", source_id: "10" },
        { title: "Community wall photos", source_id: "457239019" },
        { title: "Community wall photos", source_id: "457239546" },
      ]).map((chip) => chip.key),
    ).toEqual(["Community wall photos", "Концерт ГаражСарай 01.02.2024"]);
  });

  it("keeps every photo of an album together when other albums sit between them", () => {
    const groups = groupMediaByAlbum([
      { id: 1, title: "D.E.R.F." },
      { id: 2, title: "D.E.R.F." },
      { id: 3, title: "Афиши" },
      { id: 4, title: "D.E.R.F." },
    ]);
    expect(
      groups.map((group) => [group.key, group.title, group.items.map((item) => item.id)]),
    ).toEqual([
      ["D.E.R.F.", "D.E.R.F.", [1, 2, 4]],
      ["Афиши", "Афиши", [3]],
    ]);
  });

  it("lists each dated album once after photos are sorted newest first", () => {
    const groups = groupMediaByAlbum(
      sortMedia([
        {
          id: 1,
          media_type: "photo",
          album_title: "Posters",
          title: "Афиши",
          source_id: "457239546",
        },
        {
          id: 2,
          media_type: "photo",
          album_title: "D.E.R.F.",
          title: "D.E.R.F.",
          source_id: "457239542",
        },
        {
          id: 3,
          media_type: "photo",
          album_title: "Community wall photos",
          title: "Фотографии стены сообщества",
          source_id: "457239540",
        },
        {
          id: 4,
          media_type: "photo",
          album_title: "Posters",
          title: "Афиши",
          source_id: "457239080",
        },
        {
          id: 5,
          media_type: "photo",
          album_title: "Community wall photos",
          title: "Фотографии стены сообщества",
          source_id: "457239019",
        },
      ]),
    );
    expect(
      groups.map((group) => [group.key, group.title, group.items.map((item) => item.id)]),
    ).toEqual([
      ["Posters", "Афиши", [1, 4]],
      ["D.E.R.F.", "D.E.R.F.", [2]],
      ["Community wall photos", "Фотографии стены сообщества", [3, 5]],
    ]);
  });

  it("keeps community wall photos in one section after posters leave that album", () => {
    const groups = groupMediaByAlbum(
      sortMedia([
        { media_type: "photo", title: "Афиши", source_id: "457239546" },
        { media_type: "photo", title: "D.E.R.F.", source_id: "457239542" },
        { media_type: "photo", title: "Community wall photos", source_id: "457239534" },
        { media_type: "photo", title: "Community wall photos", source_id: "457239019" },
      ]),
    );
    const wallGroups = groups.filter((group) => group.title === "Community wall photos");
    expect(wallGroups).toHaveLength(1);
    expect(wallGroups[0].items).toHaveLength(2);
  });

  it("keeps the English album key and shows the catalogue title on the chip", () => {
    const photos = [
      {
        media_type: "photo",
        album_title: "Community wall photos",
        title: "Фотографии стены сообщества",
        source_id: "457239019",
      },
      {
        media_type: "photo",
        album_title: "Posters",
        title: "Афиши",
        source_id: "457239546",
      },
    ];
    expect(albumChips(photos)).toEqual([
      { key: "Posters", title: "Афиши" },
      { key: "Community wall photos", title: "Фотографии стены сообщества" },
    ]);
    expect(groupMediaByAlbum(sortMedia(photos)).map((group) => [group.key, group.title])).toEqual([
      ["Posters", "Афиши"],
      ["Community wall photos", "Фотографии стены сообщества"],
    ]);
  });

  it("keeps an English chip when the catalogue title is English", () => {
    expect(
      albumChips([
        {
          media_type: "photo",
          album_title: "Community wall photos",
          title: "Community wall photos",
          source_id: "457239019",
        },
      ]),
    ).toEqual([{ key: "Community wall photos", title: "Community wall photos" }]);
  });
});
