import { describe, expect, it } from "vitest";
import { parseDay, startOfWeek, toDayString, isoWeek } from "../src/lib/dates";
import { DEFAULT_PATTERN, shiftOn } from "../src/lib/rhythm";

describe("Schichtrhythmus Gelb", () => {
  it("hat 28 Tage", () => expect(DEFAULT_PATTERN).toHaveLength(28));

  // Abgeglichen mit "Einteilung Schicht.xlsx" (November 2026)
  it.each([
    ["2026-11-06", "F"],
    ["2026-11-08", "F12"],
    ["2026-11-09", "S"],
    ["2026-11-11", "N"],
    ["2026-11-16", "F"],
    ["2026-11-20", "N"],
    ["2026-11-22", "N12"],
    ["2026-11-25", "F"],
    ["2026-11-28", "S"],
    ["2026-11-29", "-"],
    ["2026-11-30", "N"],
    ["2026-12-01", "N"],
  ])("%s ist %s", (day, kind) => {
    expect(shiftOn(parseDay(day))).toBe(kind);
  });

  it("funktioniert auch vor dem Ankertag", () => {
    expect(shiftOn(parseDay("2026-01-01"))).toBe("-");
    expect(shiftOn(parseDay("2025-12-05"))).toBe("F");
  });
});

describe("Datumsfunktionen", () => {
  it("Wochenstart ist Montag", () => {
    expect(toDayString(startOfWeek(parseDay("2026-11-29")))).toBe("2026-11-23");
    expect(toDayString(startOfWeek(parseDay("2026-11-30")))).toBe("2026-11-30");
  });
  it("lehnt ungültige Daten ab", () => {
    expect(() => parseDay("2026-02-30")).toThrow();
  });
  it("KW", () => expect(isoWeek(parseDay("2026-11-30"))).toBe(49));
});
