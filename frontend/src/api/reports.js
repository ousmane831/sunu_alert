import { publicApi } from "./axios.js";

export const submitReport = (formData, onUploadProgress) =>
  publicApi.post("/reports/", formData, { onUploadProgress }).then((r) => r.data);

export const trackReport = (reference, code) =>
  publicApi.post("/reports/track/", { reference, code }).then((r) => r.data);

export const clarifyReport = (reference, code, answer) =>
  publicApi.post("/reports/clarify/", { reference, code, answer }).then((r) => r.data);

export const fetchTrackedMedia = (reference, code, kind) =>
  publicApi
    .post("/reports/track/media/", { reference, code, kind }, { responseType: "blob" })
    .then((r) => URL.createObjectURL(r.data));

export const getPublicStats = () => publicApi.get("/public/stats/").then((r) => r.data);
export const getHealth = () => publicApi.get("/health/").then((r) => r.data);
