# Guided page tours

Every authenticated HTML page in the integrated MBA and Ethics workspaces has a **Page tour** button at the bottom right. It introduces the signed-in role, navigation, visible headings, forms and tables. It never submits forms or changes a workflow record.

Select Next, Back, Skip tour or Finish. Escape closes the tour. Keyboard focus stays in the tour while it is open and returns to the launch button when it closes. The original page scroll position is restored. No external tour library or network service is required.

Completion preferences are stored in this browser per account, workspace, role, page and dashboard tab. A new browser or cleared browser storage shows the first-visit invitation again. Tours remain available after completion. Private browsing or blocked storage does not prevent tours from working.

The content is built when the user starts the tour, using only headings and controls currently visible to their account. Collapsed sections are included after the user opens them and restarts the tour. A tour does not reveal or grant access to restricted pages.

Page-specific explanations can be attached to a visible heading with `data-tour-title` and `data-tour-description`. Otherwise shared subject guidance is selected from the heading text, with a general section explanation for unrecognised headings. Future headings are included automatically; developers should add explicit descriptions for specialised functionality.
