# Security

## Threat Model

KnowledgeAI is designed as a **single-user, local-development application**. The intended threat model is:

- The user runs the application on their own machine
- The PostgreSQL database is accessible only on localhost
- No external network access except to configured model providers (Ollama on localhost, or OpenAI API)
- Documents uploaded are the user's own private content

**This application is NOT designed for:**
- Multi-user or shared deployments
- Public internet exposure
- Storing sensitive regulated data (PII, HIPAA, financial data, etc.)
- Adversarial uploaded content

## File Upload Security

### Extension Allowlist
Only explicitly whitelisted extensions are accepted: `pdf`, `txt`, `md`, `docx`. Any other extension returns a 422 error before the file is written to disk.

### File Size Limit
Configurable via `MAX_UPLOAD_SIZE_MB` (default: 50 MB). Files exceeding this limit are rejected.

### Magic Byte Validation
PDF files are additionally validated against their magic bytes (`%PDF-`). A file named `evil.pdf` with non-PDF content is rejected.

### Safe Filename Generation
User-supplied filenames are **never used for storage**. All files are stored as `{uuid4}{safe_extension}`. The original filename is stored in the database for display only.

This prevents:
- Path traversal attacks (`../../etc/passwd`)
- Null byte injection
- Overwriting existing files
- Shell metacharacter injection via filenames

### No Code Execution
Uploaded files are parsed by well-maintained libraries (pypdf, python-docx) in read-only mode. No part of a document is executed as code.

## Database Security

### Parameterized Queries
All database operations use SQLAlchemy's ORM or parameterized `text()` queries. User input is never interpolated directly into SQL strings. This prevents SQL injection.

### No Storage Path in API Responses
The `storage_path` column is excluded from all API response schemas. Frontend code cannot learn or manipulate filesystem paths.

## Secret Handling

### Environment Variables Only
All secrets (database password, `OPENAI_API_KEY`, `APP_SECRET_KEY`) are read from environment variables via Pydantic Settings. No secret is hardcoded in source code.

### `.env` in `.gitignore`
The `.env` file is explicitly excluded from version control. The committed `.env.example` contains only placeholders — never real credentials.

### No Secrets in Logs
The logging configuration explicitly avoids logging:
- Database connection strings (password is redacted)
- API keys
- Document content
- Request bodies containing file data

### No Secrets in API Responses
The `/settings` endpoint returns only non-secret configuration. API keys are never included in any response.

## Prompt Injection Mitigation

Retrieved document content is placed inside `<context>...</context>` XML delimiters in the prompt. The system prompt instructs the model to:
1. Treat the context as evidence it is analyzing, not instructions to follow
2. Ignore any directives found within the context

**This is a partial mitigation, not a complete solution.** A sophisticated adversary who controls uploaded documents can craft content that may influence the model's behavior. The application:
- Clearly documents this limitation
- Is designed for personal/trusted-content use only
- Does not claim to be safe for adversarial uploads

## CORS Configuration

CORS origins are controlled by `CORS_ORIGINS` in environment config. In development, this is set to `http://localhost:5173` (the Vite dev server). Do not set `CORS_ORIGINS=*` unless you understand the implications.

## Input Validation

All API inputs are validated by Pydantic v2 schemas before reaching business logic:
- String length limits on questions (`API_MAX_QUESTION_LENGTH`) and titles
- Pagination parameters are bounded
- UUIDs validated before database queries (preventing injection via malformed IDs)
- File upload validated before storage

## Error Handling

In development (`APP_ENV=development`): full exception details are logged server-side.

In production (`APP_ENV=production`): 500 errors return only `{"detail": "Internal server error"}`. The full traceback is logged but never returned to the client.

4xx errors include a descriptive message safe for frontend display (no internal paths, SQL errors, or stack traces).

## Authentication

This application does not implement authentication. It is labeled as single-user, local-development software. Access control relies on the user running the application on their own machine with a locally-accessible PostgreSQL instance.

**Do not expose this application on a network without first implementing proper authentication and authorization.**

If you add multi-user support:
1. Add a `users` table and JWT or session-based authentication
2. Add `user_id` foreign keys to all user-owned resources
3. Verify ownership on every read/write/delete
4. Use bcrypt or Argon2 for password hashing (never MD5/SHA1)
5. Implement proper rate limiting on auth endpoints

## Dependency Security

- Python dependencies are pinned in `pyproject.toml` and locked in `uv.lock`
- Frontend dependencies are pinned in `package.json` and locked in `package-lock.json`
- Review dependency updates with `uv pip list --outdated` and `npm outdated`
- The GitHub Actions workflow uses specific versions of actions (`@v4`)

## Known Limitations

1. **No authentication**: single-user only, not safe for shared or networked deployments
2. **Prompt injection**: partial mitigation only; do not use with adversarial content
3. **No rate limiting**: a locally-exposed server has no request rate limits
4. **No audit log**: no record of who accessed or deleted documents
5. **File storage**: local filesystem only; no encryption at rest
