# Putting the pages online

Both pages go to Unity Folio, the firm's home for HTML pages, through its MCP. The client reads
theirs in Unity OS, the firm's client platform, where a Folio page can be attached to the client's
service as a deliverable.

`project.json` holds the two page IDs under `folio` once the pages exist.

## Upload a page

The pages carry their data, so they can pass Folio's 100 KB limit for inline saves. Always upload
the file from disk:

1. `create_upload_link` with `page_id` for an existing page, or `title` and `folder` for a new one
   (for example "Clients/<client>").
2. Run the returned `curlCommand` with the page file. If it cannot run, give the user the
   `fallbackUrl` from the same response.
3. A new page is a private draft. Record its ID in `project.json` under `folio`.

The internal page is for the team only. On the user's go, `share_page` with `mode: email_link` and
the team's email addresses (or the firm's domain), which lets them view it after signing in.
`mode: colleagues` makes people editors and notifies them, so use it only for someone who will edit
the page. Tell the user exactly who can open it.

## The client page

**Through Unity OS (preferred).** When a Folio call returns `sendToUnityOsUrl`, give the user that
link. In Unity OS they attach the page to the project's service as a deliverable, then publish it to
the client. Each later week's upload is a new version of the same page, and the client sees it once
the user publishes the update in Unity OS (the deliverable's History). Unity OS's guide "Attach a
Folio page as a deliverable" walks through it.

**Through a Folio link (until Unity OS offers Folio deliverables in production).** On the user's go,
`share_page` with `mode: email_link` and the client readers' email addresses or their domain. Each
reader gets a code by email. Links expire, at most 365 days after they are made, so set
`expires_in_days` to cover the engagement and say when it ends. Tell the user exactly who can open
it.

After every upload, open the page the client uses and check it shows this week's date.

Never make a public link, and never share the internal page with the client.
