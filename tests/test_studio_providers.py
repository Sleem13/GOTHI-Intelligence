from backend.gothi.studio_providers import Workspace, configured_providers


def test_connected_workspaces_require_future_explicit_configuration():
    assert {item.value for item in Workspace} == {
        "google_sheets", "google_slides", "google_drive", "microsoft_365", "sharepoint",
    }
    assert configured_providers() == ()
