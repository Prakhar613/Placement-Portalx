export const getToken = () => localStorage.getItem("token");

function firstMessage(body) {
  if (!body) return "Something went wrong";
  if (body.detail) return body.detail;
  const [field, value] = Object.entries(body)[0] || [];
  const text = Array.isArray(value) ? value[0] : typeof value === "object" ? Object.values(value)[0] : value;
  return field ? `${field.replaceAll("_", " ")}: ${text}` : "Something went wrong";
}

async function request(path, { method = "GET", body } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const response = await fetch(`/api${path}`, { method, headers, body });
  if (response.status === 401 && token) {
    localStorage.removeItem("token");
    window.location.assign("/login");
  }
  if (!response.ok) throw new Error(firstMessage(await response.json().catch(() => null)));
  return response;
}

export const api = {
  get: (path) => request(path).then((r) => r.json()),
  post: (path, body) => request(path, { method: "POST", body }).then((r) => r.json()),
  put: (path, body) => request(path, { method: "PUT", body }).then((r) => r.json()),
  patch: (path, body) => request(path, { method: "PATCH", body }).then((r) => r.json()),
  // Downloads need the Authorization header, so a plain <a href> will not work.
  async download(path, filename) {
    const blob = await (await request(path)).blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
    URL.revokeObjectURL(link.href);
  },
};
