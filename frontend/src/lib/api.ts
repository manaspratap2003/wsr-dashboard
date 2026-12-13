let csrfToken = "";
export function setCsrfToken(value: string) {
  csrfToken = value;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  if (csrfToken && !["GET", "HEAD"].includes(options.method || "GET"))
    headers.set("X-CSRF-Token", csrfToken);
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...options,
      headers,
      credentials: "include",
    });
  } catch {
    throw new ApiError(
      0,
      "The backend is unavailable. Check that FastAPI is running.",
    );
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const message =
      typeof payload.detail === "string"
        ? payload.detail
        : Array.isArray(payload.detail)
          ? payload.detail.map((item: { msg: string }) => item.msg).join(" ")
          : "The request could not be completed.";
    if (
      response.status === 401 &&
      path !== "/auth/login" &&
      path !== "/auth/me"
    )
      window.dispatchEvent(new Event("wsr:session-expired"));
    throw new ApiError(response.status, message);
  }
  return response.json();
}

export async function downloadReport(report: {
  id: string;
  title: string;
  date: string;
}) {
  const response = await fetch(`/api/reports/${report.id}/download`, {
    credentials: "include",
  });
  if (!response.ok)
    throw new ApiError(
      response.status,
      "The saved presentation could not be downloaded.",
    );
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${report.title.replace(/[^a-z0-9 -]/gi, "")}-${report.date}.pptx`;
  anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
