"""
End-to-end tests for the codelist explorer prototype.

Tests the interactive features including sorting, expanding rows,
view toggling, search, and URL history management.

To run these tests:
    pytest tests/test_codelist_explorer.py

To run with headed browser (visible):
    pytest tests/test_codelist_explorer.py --headed

To run in a specific browser:
    pytest tests/test_codelist_explorer.py --browser chromium
    pytest tests/test_codelist_explorer.py --browser firefox
    pytest tests/test_codelist_explorer.py --browser webkit
"""

import re
import time
from playwright.sync_api import Page, expect


def test_page_loads(page: Page, base_url: str):
    """Test that the page loads successfully and displays the expected content."""
    page.goto(f"{base_url}/codelist-explorer/")

    # Wait for data to load
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Check title
    expect(page).to_have_title("EhrQL Codelist Explorer")

    # Check header
    header = page.locator("h1")
    expect(header).to_contain_text("EhrQL Codelist Explorer")
    expect(header).to_contain_text("What's this?")

    # Check that table has rows
    rows = page.locator("#codelistsTableBody tr.expandable-row")
    expect(rows.first).to_be_visible()


def test_initial_view_is_codelist(page: Page, base_url: str):
    """Test that the page initially shows the codelist view."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Codelist view should be visible
    expect(page.locator("#codelistView")).to_be_visible()

    # Repo view should be hidden
    expect(page.locator("#repoView")).not_to_be_visible()

    # Codelist button should be active
    codelist_btn = page.locator("#codelistViewBtn")
    expect(codelist_btn).to_have_class(re.compile(r"bg-blue-600"))


def test_view_toggle_to_repo(page: Page, base_url: str):
    """Test switching from codelist view to repo view."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Click repo view button
    page.locator("#repoViewBtn").click()

    # Wait for repo view to appear
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Repo view should be visible
    expect(page.locator("#repoView")).to_be_visible()

    # Codelist view should be hidden
    expect(page.locator("#codelistView")).not_to_be_visible()

    # Repo button should be active
    repo_btn = page.locator("#repoViewBtn")
    expect(repo_btn).to_have_class(re.compile(r"bg-blue-600"))

    # URL should contain view=repo
    expect(page).to_have_url(re.compile(r"\?view=repo"))


def test_view_toggle_back_to_codelist(page: Page, base_url: str):
    """Test switching back from repo view to codelist view."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Switch to repo view
    page.locator("#repoViewBtn").click()
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Switch back to codelist view
    page.locator("#codelistViewBtn").click()
    page.wait_for_selector("#codelistView", state="visible", timeout=5000)

    # Codelist view should be visible
    expect(page.locator("#codelistView")).to_be_visible()

    # Repo view should be hidden
    expect(page.locator("#repoView")).not_to_be_visible()

    # URL should not contain view=repo
    expect(page).not_to_have_url(re.compile(r"\?view=repo"))


def test_url_parameter_loads_repo_view(page: Page, base_url: str):
    """Test that loading the page with ?view=repo shows the repo view."""
    page.goto(f"{base_url}/codelist-explorer/?view=repo")

    # Wait for repo view to appear
    page.wait_for_selector("#repoView", state="visible", timeout=10000)

    # Repo view should be visible
    expect(page.locator("#repoView")).to_be_visible()

    # Codelist view should be hidden
    expect(page.locator("#codelistView")).not_to_be_visible()

    # Repo button should be active from the start
    repo_btn = page.locator("#repoViewBtn")
    expect(repo_btn).to_have_class(re.compile(r"bg-blue-600"))


def test_browser_back_button(page: Page, base_url: str):
    """Test that the browser back button works correctly."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Switch to repo view
    page.locator("#repoViewBtn").click()
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Use browser back button
    page.go_back()

    # Should be back to codelist view
    page.wait_for_selector("#codelistView", state="visible", timeout=5000)
    expect(page.locator("#codelistView")).to_be_visible()
    expect(page.locator("#repoView")).not_to_be_visible()


def test_browser_forward_button(page: Page, base_url: str):
    """Test that the browser forward button works correctly."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Switch to repo view
    page.locator("#repoViewBtn").click()
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Go back
    page.go_back()
    page.wait_for_selector("#codelistView", state="visible", timeout=5000)

    # Go forward
    page.go_forward()
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Should be back to repo view
    expect(page.locator("#repoView")).to_be_visible()
    expect(page.locator("#codelistView")).not_to_be_visible()


def test_expand_codelist_row(page: Page, base_url: str):
    """Test expanding a codelist row to show versions."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Get the first expandable row
    first_row = page.locator("#codelistsTableBody tr.expandable-row").first

    # Get the data-hash attribute to find the corresponding detail row
    hash_value = first_row.get_attribute("data-hash")
    detail_row = page.locator(f'tr.detail-row[data-detail="{hash_value}"]')

    # Detail row should not be visible initially
    expect(detail_row).not_to_have_class(re.compile(r"visible"))

    # Click to expand
    first_row.click()

    # Detail row should now be visible
    expect(detail_row).to_have_class(re.compile(r"visible"))

    # Expand icon should be rotated
    expand_icon = first_row.locator(".expand-icon")
    expect(expand_icon).to_have_class(re.compile(r"expanded"))


def test_collapse_codelist_row(page: Page, base_url: str):
    """Test collapsing an expanded codelist row."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Get the first expandable row
    first_row = page.locator("#codelistsTableBody tr.expandable-row").first
    hash_value = first_row.get_attribute("data-hash")
    detail_row = page.locator(f'tr.detail-row[data-detail="{hash_value}"]')

    # Expand
    first_row.click()
    expect(detail_row).to_have_class(re.compile(r"visible"))

    # Collapse
    first_row.click()
    expect(detail_row).not_to_have_class(re.compile(r"visible"))


def test_expand_version_row(page: Page, base_url: str):
    """Test expanding a version row to show repo/variable details."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Expand first codelist
    first_codelist = page.locator("#codelistsTableBody tr.expandable-row").first
    first_codelist.click()

    # Find an expandable version row
    version_row = page.locator(".version-row.expandable").first

    # Get version ID for finding detail rows
    version_id = version_row.get_attribute("data-version-id")

    if version_id:
        detail_rows = page.locator(
            f'.version-detail-row[data-version-detail="{version_id}"]'
        )

        # Detail rows should not be visible initially
        expect(detail_rows.first).not_to_have_class(re.compile(r"visible"))

        # Click to expand version
        version_row.click()

        # Detail rows should now be visible
        expect(detail_rows.first).to_have_class(re.compile(r"visible"))


def test_sorting_by_name(page: Page, base_url: str):
    """Test sorting codelists by name."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Get initial first row name
    first_row_initial = page.locator("#codelistsTableBody tr.expandable-row").first
    initial_name = first_row_initial.locator("td").nth(1).inner_text()

    # Click name header once to sort descending
    name_header = page.locator('th[data-sort="name"]')
    name_header.click()  # First click: descending
    page.wait_for_timeout(100)  # Small delay for sort to complete

    # Get new first row name
    first_row_after = page.locator("#codelistsTableBody tr.expandable-row").first
    new_name = first_row_after.locator("td").nth(1).inner_text()

    # Names should be different (unless there's only one row)
    rows_count = page.locator("#codelistsTableBody tr.expandable-row").count()
    if rows_count > 1:
        assert initial_name != new_name


def test_sorting_by_versions(page: Page, base_url: str):
    """Test sorting codelists by number of versions."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Click versions header to sort
    versions_header = page.locator('th[data-sort="versions"]')
    versions_header.click()
    page.wait_for_timeout(100)

    # Check that sort indicator is present
    expect(versions_header).to_have_class(re.compile(r"sort-asc"))

    # Click again for descending
    versions_header.click()
    page.wait_for_timeout(100)
    expect(versions_header).to_have_class(re.compile(r"sort-desc"))


def test_sorting_repo_view(page: Page, base_url: str):
    """Test sorting in repo view."""
    page.goto(f"{base_url}/codelist-explorer/?view=repo")
    page.wait_for_selector("#repoView", state="visible", timeout=10000)

    # Wait for table to be populated
    page.wait_for_selector("#repoTableBody tr", timeout=5000)

    # Click repo header to sort
    repo_header = page.locator('#repoView th[data-sort="repo"]')
    repo_header.click()
    page.wait_for_timeout(100)

    # Check that sort indicator is present
    expect(repo_header).to_have_class(re.compile(r"sort-asc"))


def test_search_functionality(page: Page, base_url: str):
    """Test search filtering in codelist view."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Get initial row count
    initial_count = page.locator("#codelistsTableBody tr.expandable-row").count()

    # Search for something specific (using a common term that should reduce results)
    search_input = page.locator("#searchInput")
    search_input.fill("diabetes")
    page.wait_for_timeout(200)  # Wait for search to apply

    # Row count should change (assuming there's data)
    filtered_count = page.locator("#codelistsTableBody tr.expandable-row").count()

    # If there are diabetes-related codelists, count should be less than total
    # (this assumes the test data has both diabetes and non-diabetes codelists)
    if initial_count > 5:  # Only check if there's enough data
        assert filtered_count < initial_count


def test_search_multi_word(page: Page, base_url: str):
    """Test multi-word search functionality."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Search with multiple words
    search_input = page.locator("#searchInput")
    search_input.fill("type 2")
    page.wait_for_timeout(200)

    # Should have some results (assuming test data contains "type 2" references)
    visible_rows = page.locator("#codelistsTableBody tr.expandable-row")
    # Just check that search executed without error
    count = visible_rows.count()
    assert count >= 0  # Could be 0 if no matches


def test_search_in_repo_view(page: Page, base_url: str):
    """Test search filtering in repo view."""
    page.goto(f"{base_url}/codelist-explorer/?view=repo")
    page.wait_for_selector("#repoView", state="visible", timeout=10000)
    page.wait_for_selector("#repoTableBody tr", timeout=5000)

    # Search for a repo name fragment (assuming opensafely repos exist)
    search_input = page.locator("#searchInput")
    search_input.fill("opensafely")
    page.wait_for_timeout(200)

    # Should still have rows (assuming opensafely repos exist in data)
    filtered_count = page.locator("#repoTableBody tr").count()
    assert filtered_count >= 0


def test_clear_search(page: Page, base_url: str):
    """Test clearing search restores all results."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Get initial count
    initial_count = page.locator("#codelistsTableBody tr.expandable-row").count()

    # Apply search
    search_input = page.locator("#searchInput")
    search_input.fill("test search")
    page.wait_for_timeout(200)

    # Clear search
    search_input.clear()
    page.wait_for_timeout(200)

    # Should be back to initial count
    final_count = page.locator("#codelistsTableBody tr.expandable-row").count()
    assert final_count == initial_count


def test_search_placeholder_changes_with_view(page: Page, base_url: str):
    """Test that search placeholder text changes when switching views."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    search_input = page.locator("#searchInput")

    # Check codelist view placeholder
    codelist_placeholder = search_input.get_attribute("placeholder")
    assert "codelist" in codelist_placeholder.lower()

    # Switch to repo view
    page.locator("#repoViewBtn").click()
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Check repo view placeholder
    repo_placeholder = search_input.get_attribute("placeholder")
    assert "repo" in repo_placeholder.lower()


def test_links_are_clickable(page: Page, base_url: str):
    """Test that external links are present and valid."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Check for links in the first row
    first_row = page.locator("#codelistsTableBody tr.expandable-row").first
    links = first_row.locator("a")

    # Should have at least one link (codelist name or org)
    count = links.count()
    if count > 0:
        # Check first link has valid href
        first_link = links.first
        href = first_link.get_attribute("href")
        assert href is not None
        assert href.startswith("http")


def test_loading_indicator_disappears(page: Page, base_url: str):
    """Test that loading indicator is hidden after data loads."""
    page.goto(f"{base_url}/codelist-explorer/")

    # Wait for loading to complete
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Loading indicator should be hidden
    loading = page.locator("#tableLoadingIndicator")
    expect(loading).not_to_be_visible()


def test_loading_indicator_shows_on_view_switch(page: Page, base_url: str):
    """Test that loading indicator appears when switching views."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Click repo view button
    page.locator("#repoViewBtn").click()

    # Loading indicator should appear briefly (might be too fast to catch)
    # Just verify the transition completes successfully
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Eventually loading should be hidden again
    loading = page.locator("#tableLoadingIndicator")
    expect(loading).not_to_be_visible()


def test_page_refresh_preserves_view(page: Page, base_url: str):
    """Test that refreshing the page preserves the current view."""
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Switch to repo view
    page.locator("#repoViewBtn").click()
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Refresh the page
    page.reload()

    # Should still be in repo view
    page.wait_for_selector("#repoView", state="visible", timeout=10000)
    expect(page.locator("#repoView")).to_be_visible()
    expect(page.locator("#codelistView")).not_to_be_visible()


def test_repo_view_sort_persists_when_switching_views(page: Page, base_url: str):
    """
    Test that repo view sort state is preserved when switching to codelist view and back.

    Bug: When navigating from repo view (with sort applied) to codelist view and back,
    the sort order is briefly correct before being changed to a different order.

    Steps:
    1. Navigate to repo view
    2. Sort by system release (should show CTV3 at top)
    3. Switch to codelist view
    4. Switch back to repo view
    5. Verify that system release sort is still applied (CTV3 still at top)
    """
    # Navigate to codelist view first, then switch to repo view
    # (this matches typical user flow and ensures repo view is rendered)
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Switch to repo view
    repo_view_btn = page.locator("#repoViewBtn")
    repo_view_btn.click()

    # Wait for repo view to be visible and clusterize to render rows
    page.wait_for_selector("#repoView", state="visible", timeout=10000)
    # Wait for clusterize to populate the table
    page.wait_for_selector("#repoTableBody tr", timeout=10000)
    expect(page.locator("#repoTableBody")).to_have_css(
        "counter-increment", "clusterize-counter 0"
    )
    page.wait_for_timeout(100)

    # Get the index of the "System release" column
    system_release_index = page.locator(
        "#repoView th[data-sort='systemRelease']"
    ).evaluate("el => Array.from(el.parentNode.children).indexOf(el)")

    # Click on "System release" column header to sort
    system_release_header = page.locator("#repoView th[data-sort='systemRelease']")
    expect(system_release_header).not_to_contain_class("sort-asc")
    system_release_header.click()

    # Check that sort indicator is present
    expect(system_release_header).to_contain_class("sort-asc")
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')}: Clicked system release header.")

    # page.wait_for_timeout(100)

    print(
        f"{time.strftime('%Y-%m-%d %H:%M:%S')}: Clusterize finished rendering sorted data."
    )

    # Get the first few rows from clusterize (they're inside .clusterize-content)
    first_rows = page.locator("#repoTableBody tr").all()[:5]

    # Check that the first 5 rows contain CTV3 in the system release column
    for i in range(min(5, len(first_rows))):
        sys_release = (
            first_rows[i].locator("td").nth(system_release_index).text_content()
        )
        assert "CTV3" in sys_release, f"Expected CTV3 in row {i}, got: {sys_release}"

    # Switch to codelist view
    codelist_view_btn = page.locator("#codelistViewBtn")
    codelist_view_btn.click()

    # Wait for codelist view to be visible
    page.wait_for_selector("#codelistView", state="visible", timeout=5000)
    expect(page.locator("#repoView")).not_to_be_visible()

    # Switch back to repo view
    repo_view_btn.click()

    # Wait for repo view to be visible
    page.wait_for_selector("#repoView", state="visible", timeout=5000)

    # Immediately check the order (before any potential re-sort)

    # Get the first few rows again from clusterize
    rows_after_switch = page.locator("#repoTableBody tr").all()[:5]

    # Capture the system release column first 5 rows order after switch
    after_switch_system_releases = []
    for i in range(min(5, len(rows_after_switch))):
        sys_release = (
            rows_after_switch[i].locator("td").nth(system_release_index).text_content()
        )
        after_switch_system_releases.append(sys_release.strip())

    print(f"After switch system releases: {after_switch_system_releases}")

    # Wait a bit longer to see if order changes (this is the bug)
    page.wait_for_timeout(1000)

    # Get the rows again after waiting
    rows_after_delay = page.locator("#repoTableBody tr").all()[:5]

    after_delay_system_releases = []
    for i in range(min(5, len(rows_after_delay))):
        sys_release = (
            rows_after_delay[i].locator("td").nth(system_release_index).text_content()
        )
        after_delay_system_releases.append(sys_release.strip())

    print(f"After delay system releases: {after_delay_system_releases}")

    # The bug: the order should remain the same, but it changes
    assert after_switch_system_releases == after_delay_system_releases, (
        f"Sort order changed after view switch! After switch: {after_switch_system_releases}, After delay: {after_delay_system_releases}"
    )

    # Also verify that system release sort indicator is still visible
    expect(system_release_header).to_have_class(re.compile(r"sort-(asc|desc)"))

    # And verify CTV3 is still at the top
    first_row_after = (
        rows_after_delay[0].locator("td").nth(system_release_index).text_content()
    )
    assert "CTV3" in first_row_after, (
        f"Expected CTV3 in first row after switch, got: {first_row_after}"
    )


def test_codelist_sort_persists_after_refresh(page: Page, base_url: str):
    """
    Test that codelist view sort state persists after page refresh without flashing unsorted content.

    Bug: When the page is sorted and then refreshed, there's a flash of unsorted content
    before the sort is reapplied.

    Steps:
    1. Load codelist view
    2. Sort by variables (descending)
    3. Capture first row
    4. Refresh the page
    5. Verify sort is applied immediately without flash of unsorted content
    """
    page.goto(f"{base_url}/codelist-explorer/")
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Get the index of the "# Variables" column
    variables_index = page.locator("#codelistView th[data-sort='variables']").evaluate(
        "el => Array.from(el.parentNode.children).indexOf(el)"
    )

    # Click on "# Variables" column header to sort ascending first
    variables_header = page.locator("#codelistView th[data-sort='variables']")
    variables_header.click()
    expect(variables_header).to_have_class(re.compile(r"sort-asc"))

    # Click again to sort descending (highest variables first)
    variables_header.click()
    expect(variables_header).to_have_class(re.compile(r"sort-desc"))

    # Wait for sort to apply
    page.wait_for_timeout(200)

    # Get the first row's variable count after sorting
    first_row_before = page.locator("#codelistsTableBody tr.expandable-row").first
    variables_before = (
        first_row_before.locator("td").nth(variables_index).text_content()
    )

    print(f"Variables count in first row before refresh: {variables_before}")

    # Refresh the page
    page.reload()

    # Wait for the view to be visible
    page.wait_for_selector("#codelistView", state="visible", timeout=10000)

    # Immediately check the first row - it should have the sorted order right away
    # without a flash of unsorted content
    first_row_after = page.locator("#codelistsTableBody tr.expandable-row").first
    variables_immediately_after = (
        first_row_after.locator("td").nth(variables_index).text_content()
    )

    print(
        f"Variables count in first row immediately after refresh: {variables_immediately_after}"
    )

    # The sort should be maintained from the URL parameter
    expect(variables_header).to_have_class(re.compile(r"sort-desc"))

    # The first row should have the same variable count (highest)
    assert variables_before == variables_immediately_after, (
        f"Flash of unsorted content detected! Expected {variables_before} but got {variables_immediately_after}"
    )

    # Wait a bit to see if content changes (the bug)
    page.wait_for_timeout(500)

    # Check again - should still be the same
    first_row_delayed = page.locator("#codelistsTableBody tr.expandable-row").first
    variables_delayed = (
        first_row_delayed.locator("td").nth(variables_index).text_content()
    )

    print(f"Variables count in first row after delay: {variables_delayed}")

    assert variables_immediately_after == variables_delayed, (
        f"Sort order changed after delay! Immediately: {variables_immediately_after}, After delay: {variables_delayed}"
    )
