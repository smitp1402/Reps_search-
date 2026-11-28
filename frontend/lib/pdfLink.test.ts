import { describe, expect, it } from "vitest";

import { atPage } from "./pdfLink";

describe("atPage", () => {
  it("adds the page for the PDF viewer", () => {
    expect(atPage("blob:http://x/abc", 2)).toBe("blob:http://x/abc#page=2");
  });

  it("leaves the link alone without a usable page", () => {
    expect(atPage("blob:http://x/abc", null)).toBe("blob:http://x/abc");
    expect(atPage("blob:http://x/abc", 0)).toBe("blob:http://x/abc");
    expect(atPage("blob:http://x/abc", 1.5)).toBe("blob:http://x/abc");
  });
});
