# CIRCUIT frontend

The CIRCUIT user interface is a React and TypeScript application built with
Vite. For prerequisites, backend setup, environment variables, API details,
and project safety boundaries, see the [root README](../README.md).

## Local development

```bash
cp .env.example .env
yarn install --frozen-lockfile
yarn dev --host 127.0.0.1
```

The frontend defaults to `http://localhost:5173`. Set
`REACT_APP_BACKEND_URL` in `.env` to the backend base URL without `/api`.

## Checks

```bash
yarn typecheck
yarn build
```
