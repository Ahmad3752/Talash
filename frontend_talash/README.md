# Talash frontend

The React app for uploading CVs, browsing candidates and comparing scores. The
[main README](../README.md) covers the backend and the whole project.

```bash
npm ci
npm run dev       # http://localhost:5173
npm run lint
npm test
npm run build     # writes dist/
```

`VITE_API_URL` is the address of the backend, `http://localhost:8000` by default. It is read at
build time. Set it in a `.env` file here or in the environment.

```
src/
  pages/        one file per route
  components/   shared parts, and candidate/, upload/, rankings/ for one page each
  hooks/        loading, polling and sending data
  utils/        formatting, grades and ranking, with tests
  api/          the HTTP client
```

"Email Candidate" on the Summary tab sends the candidate a real email. It needs the SMTP
settings on the backend.
