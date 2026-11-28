import { describe, expect, it } from "vitest";
import { parseDay } from "../src/lib/dates";
import { isActiveOn, proratedQuota } from "../src/lib/quota";

describe("Pflichtanzahl anteilig", () => {
  it("volles Jahr", () => expect(proratedQuota(6, 2026, parseDay("2020-01-01"), null)).toBe(6));
  it("Eintritt 1. Juli", () => expect(proratedQuota(6, 2026, parseDay("2026-07-01"), null)).toBe(3));
  it("Austritt Ende März", () =>
    expect(proratedQuota(6, 2026, parseDay("2020-01-01"), parseDay("2026-03-31"))).toBe(1));
  it("nicht im Jahr aktiv", () =>
    expect(proratedQuota(6, 2026, parseDay("2027-01-01"), null)).toBe(0));
});

describe("aktiv an einem Tag", () => {
  it("inklusive Ein- und Austrittstag", () => {
    const e = parseDay("2026-03-01");
    const x = parseDay("2026-03-31");
    expect(isActiveOn(parseDay("2026-03-01"), e, x)).toBe(true);
    expect(isActiveOn(parseDay("2026-03-31"), e, x)).toBe(true);
    expect(isActiveOn(parseDay("2026-04-01"), e, x)).toBe(false);
    expect(isActiveOn(parseDay("2026-02-28"), e, x)).toBe(false);
  });
});
