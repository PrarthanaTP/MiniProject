import axios from "axios";

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || "/api" });

const get = (url, config) => api.get(url, config).then((r) => r.data);

export const createFromGithub = (url) => api.post("/repositories/github", { url }).then((r) => r.data);
export const createFromZip = (file) => {
  const form = new FormData();
  form.append("file", file);
  return api.post("/repositories/upload", form).then((r) => r.data);
};

export const getStatus = (id) => get(`/repositories/${id}/status`);
export const getOverview = (id) => get(`/repositories/${id}/overview`);
export const getTechnologies = (id) => get(`/repositories/${id}/technologies`);
export const getFiles = (id) => get(`/repositories/${id}/files`);
export const getFile = (id, path) => get(`/repositories/${id}/file`, { params: { path } });
export const getGraph = (id) => get(`/repositories/${id}/graph`);
export const getReadingOrder = (id) => get(`/repositories/${id}/reading-order`);
export const getChat = (id) => get(`/repositories/${id}/chat`);
export const askQuestion = (id, question) => api.post(`/repositories/${id}/chat`, { question }).then((r) => r.data);

/** Turn an axios/FastAPI error into a sentence a person can act on. */
export function errorMessage(err) {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg;
  if (err?.code === "ERR_NETWORK") return "Can't reach the server. Is the backend running on port 8000?";
  return err?.message || "Something went wrong.";
}
