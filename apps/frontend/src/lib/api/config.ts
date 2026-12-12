export function parseApiBaseUrl(value: string): string {
  const message =
    "NEXT_PUBLIC_API_BASE_URL must be an HTTP(S) origin without credentials, path, query, or fragment.";
  try {
    const url = new URL(value);
    if (
      !["http:", "https:"].includes(url.protocol) ||
      url.username ||
      url.password ||
      (url.pathname !== "/" && url.pathname !== "") ||
      url.search ||
      url.hash ||
      value.includes("?") ||
      value.includes("#") ||
      /\s/.test(value)
    ) {
      throw new Error(message);
    }
    return url.origin;
  } catch {
    throw new Error(message);
  }
}

export function getApiBaseUrl(): string {
  return parseApiBaseUrl(
    process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000",
  );
}
