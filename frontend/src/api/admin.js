import { adminApi, publicApi } from "./axios.js";

export const login = (username, password) =>
  publicApi.post("/auth/token/", { username, password }).then((r) => r.data);

export const getMe = () => adminApi.get("/auth/me/").then((r) => r.data);
export const getDashboard = () => adminApi.get("/admin/dashboard/").then((r) => r.data);
export const listReports = (params) => adminApi.get("/admin/reports/", { params }).then((r) => r.data);
export const getReport = (id) => adminApi.get(`/admin/reports/${id}/`).then((r) => r.data);
export const updateStatus = (id, report_status, comment) =>
  adminApi.patch(`/admin/reports/${id}/status/`, { report_status, comment }).then((r) => r.data);
export const addNote = (id, content) => adminApi.post(`/admin/reports/${id}/note/`, { content }).then((r) => r.data);
export const fetchAdminMedia = (id, kind) =>
  adminApi.get(`/admin/reports/${id}/media/${kind}/`, { responseType: "blob" }).then((r) => URL.createObjectURL(r.data));
