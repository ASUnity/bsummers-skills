# Putting the pages online

The pages go to Unity Folio, the firm's home for HTML pages, through its MCP. The client reads
theirs in Unity OS, the firm's client platform, where a Folio page can be attached to the client's
service as a deliverable.

`project.json` holds the page IDs under `folio` once the pages exist: `client_page_id`,
`brief_page_id` and `internal_page_id`.

## One link for the whole project

Each week is a new version of the same Folio page and the same Unity OS deliverable, never a new page.
The client's link opens on where things stand now, and the page itself holds every week before:
**Past updates** in its header opens any of them as it was given. So upload with the
`page_id` in `project.json`, and never send a link made for one week.

The brief has a link of its own. Its HTML includes step names and up to four requests. For someone
who should see the overview without any step details, send the brief PDF with the steps closed.

## Upload a page

The pages carry their data, so they can pass Folio's 100 KB limit for inline saves. Always upload
the file from disk:

1. `create_upload_link` with `page_id` for an existing page, or `title` and `folder` for a new one
   (for example "Clients/<client>").
2. Run the returned `curlCommand` with the page file. Its reply gives the `pageId`, the `pageUrl`
   and, for a client page, the `sendToUnityOsUrl` used below. If it cannot run, give the user the
   `fallbackUrl` from the link's response.
3. A new page is a private draft. Record its ID in `project.json` under `folio`. Unity OS attaches a
   private draft, so a page bound for Unity OS never needs `go_live`.

The internal page is for the team only. Ask in the grilling who in the team should see it. On the
user's go, `share_page` with `mode: email_link` and those people's email addresses (or the firm's
domain), which lets them view it after signing in. `mode: colleagues` makes people editors and
notifies them, so use it only for someone who will edit the page. Tell the user exactly who can open
it.

## The client page

**Through the Unity OS MCP, when it is connected.** Before sharing with the client, confirm
the service, version and audience, including lead contacts, and get explicit approval to share.
If access cannot be checked, stop at the team draft. Use the MCP's tools for whatever they offer: attaching this week's Folio page to the
project's service as a deliverable, sharing it with the client, and setting the service's milestones
and progress from this week's ticks. Read its tool list each time rather than assuming a step exists,
and never report a change as made unless the MCP confirms Unity OS accepted it. Any step it cannot do
falls to the portal, below.

**Through the Unity OS portal (until then).** When a Folio call returns `sendToUnityOsUrl`, give the
user that link. In Unity OS they choose the project's service and press **Add here**, then **Attach
Folio page**: it becomes a draft only the team can see. When they say yes, they choose **Share with
client** from the deliverable's **More** menu.

Sharing reaches the client contacts listed under the service's **User management**, **Client access**,
and any lead contact, who sees every service. So the first time, check that list is empty, share, open **Preview portal** there to see the page as the client will,
and only then invite the client's project lead. In their portal the page has a **Full screen** button.
**Unpublish** takes a shared page back.

**The PDF.** The page's **Export as PDF** button saves the summary or the whole update.
Unity OS and Folio show the page in a frame that is not allowed to print, so there the button says to
open the page full screen first. The PDF holds everything, whatever is filtered or folded on screen;
each past week has a PDF of its own. `build --pdf` makes two files to attach to an email or a deliverable: the
whole update, and the one-page version. The summary on its own comes only from the button.

Each later week's upload is a new version of the same Folio page, but the deliverable stays on the
version it had until someone moves it. In the service's **Deliverables** the user opens the page by
its name, then presses **Preview Folio version N**, then **Use Folio version N as draft**. That
replaces the team's draft and adds a version to the deliverable's **History**; the client keeps seeing
the last shared version until they choose **Share with client** again.

**Through a Folio link (only when Unity OS is not an option for this client).** On the user's go,
`share_page` with `mode: email_link` and the client readers' email addresses or their domain. Each
reader gets a code by email. Links expire, at most 365 days after they are made, so set
`expires_in_days` to cover the engagement and say when it ends. Tell the user exactly who can open
it.

After every upload, open the `pageUrl` and check it shows this week's date. In Unity OS, the user
checks the deliverable's **History** lists the new version before sharing it.

Never make a public link, and never share the internal page with the client.
