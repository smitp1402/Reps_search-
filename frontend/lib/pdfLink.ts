// Open a PDF at a page. "#page=N" is the standard way to ask a PDF viewer for a page
// (RFC 8118); a viewer that does not know it simply opens the first page.

export function atPage(url: string, page: number | null): string {
  if (page === null || !Number.isInteger(page) || page < 1) {
    return url;
  }
  return `${url}#page=${page}`;
}
