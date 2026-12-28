# Copyright (C) 2017-2026 Arun Sivaraman <arunsivaramanneo@gmail.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import glob
import os
import re
import subprocess
import gi
import Filenames
from Common import (
    ExpandDataObject,
    add_tree_node,
    bind1,
    bind_expander,
    create_scrollbar,
    setMargin,
    setup,
    setup_expander,
)

gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gio, Gtk

Adw.init()

_DECODE_ENTRYPOINTS = (
    "VAEntrypointVLD",
    "VAEntrypointIDCT",
    "VAEntrypointMoComp",
    "VAEntrypointDeblocking",
)

_CODEC_PREFIXES = (
    ("VAProfileMPEG2", "MPEG2"),
    ("VAProfileMPEG4", "MPEG4"),
    ("VAProfileH263", "H263"),
    ("VAProfileH264", "H264"),
    ("VAProfileHEVC", "HEVC"),
    ("VAProfileVC1", "VC1"),
    ("VAProfileJPEG", "JPEG"),
    ("VAProfileVP8", "VP8"),
    ("VAProfileVP9", "VP9"),
    ("VAProfileAV1", "AV1"),
    ("VAProfileVVC", "VVC"),
)


def _categorize_entrypoint(entrypoint: str) -> str:
    if entrypoint in _DECODE_ENTRYPOINTS or "VLD" in entrypoint:
        return "decoder"
    if "Enc" in entrypoint or entrypoint in ("VAEntrypointFEI", "VAEntrypointStats"):
        return "encoder"
    return "vpp"


def _extract_codec_name(profile: str) -> str:
    if not profile or profile == "VAProfileNone":
        return ""
    for prefix, codec in _CODEC_PREFIXES:
        if profile.startswith(prefix):
            return codec
    short = profile.removeprefix("VAProfile")
    match = re.match(r"([A-Za-z0-9]+?)(?:Simple|Main|Baseline|High|Profile|Advanced|Version|$)", short)
    return match.group(1) if match and match.group(1) else short


def parse_vainfo_output(text: str) -> dict:
    """Parse `vainfo -a` output into structured VA-API metadata and profile entries."""
    result = {
        "va_api_version": "",
        "driver_version": "",
        "profiles": [],
        "decode_codecs": [],
        "encode_codecs": [],
    }
    if not text:
        return result

    current_entry = None
    current_attr_name = None
    current_attr_values = []

    def _flush_attribute():
        nonlocal current_attr_name, current_attr_values
        if current_entry is not None and current_attr_name is not None:
            current_entry["attributes"].append((current_attr_name, list(current_attr_values)))
        current_attr_name = None
        current_attr_values = []

    def _flush_entry():
        nonlocal current_entry
        _flush_attribute()
        if current_entry is not None:
            rt_formats = []
            max_w = ""
            max_h = ""
            for attr_name, attr_vals in current_entry["attributes"]:
                joined = ", ".join(attr_vals)
                if attr_name == "VAConfigAttribRTFormat":
                    rt_formats = [v.replace("VA_RT_FORMAT_", "") for v in attr_vals]
                elif attr_name == "VAConfigAttribMaxPictureWidth":
                    max_w = joined
                elif attr_name == "VAConfigAttribMaxPictureHeight":
                    max_h = joined
            current_entry["rt_formats"] = ", ".join(rt_formats) if rt_formats else "-"
            current_entry["max_width"] = max_w or "-"
            current_entry["max_height"] = max_h or "-"
            result["profiles"].append(current_entry)
        current_entry = None

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue

        if stripped.startswith("vainfo: VA-API version:"):
            result["va_api_version"] = stripped.split(":", 2)[2].strip()
            continue
        if stripped.startswith("vainfo: Driver version:"):
            result["driver_version"] = stripped.split(":", 2)[2].strip()
            continue
        if stripped.startswith("vainfo:") or stripped.startswith("libva info:") or stripped.startswith("Trying display:") or stripped.startswith("error:"):
            continue

        if not raw_line[0].isspace() and "/" in stripped and stripped.startswith("VAProfile"):
            _flush_entry()
            profile_name, entrypoint_name = [part.strip() for part in stripped.split("/", 1)]
            current_entry = {
                "profile": profile_name,
                "entrypoint": entrypoint_name,
                "category": _categorize_entrypoint(entrypoint_name),
                "attributes": [],
                "rt_formats": "-",
                "max_width": "-",
                "max_height": "-",
            }
            continue

        if current_entry is not None:
            if ":" in stripped and stripped.split(":", 1)[0].strip().startswith("VAConfigAttrib"):
                _flush_attribute()
                attr_key, attr_val = stripped.split(":", 1)
                current_attr_name = attr_key.strip()
                val_clean = attr_val.strip()
                current_attr_values = [val_clean] if val_clean else []
            elif current_attr_name is not None:
                current_attr_values.append(stripped)

    _flush_entry()

    decode_codecs = []
    encode_codecs = []
    for entry in result["profiles"]:
        codec = _extract_codec_name(entry["profile"])
        if not codec:
            continue
        if entry["category"] == "decoder" and codec not in decode_codecs:
            decode_codecs.append(codec)
        elif entry["category"] == "encoder" and codec not in encode_codecs:
            encode_codecs.append(codec)

    result["decode_codecs"] = decode_codecs
    result["encode_codecs"] = encode_codecs
    return result


def _format_device_label(driver_version: str, device_path: str) -> str:
    """Build a concise human-readable label for a VA-API DRM render node."""
    node_name = os.path.basename(device_path) if device_path else "Default"
    if not driver_version:
        return node_name
    match = re.search(r"\bfor\s+([^(]+)", driver_version)
    if match:
        gpu_name = match.group(1).strip()
        return f"{gpu_name} ({node_name})"
    return f"{driver_version.split('(', 1)[0].strip()} ({node_name})"


def _read_vainfo_data() -> dict:
    try:
        with open(Filenames.vainfo_output_file, "r") as f:
            return parse_vainfo_output(f.read())
    except Exception:
        return parse_vainfo_output("")


def discover_vaapi_devices() -> list[dict]:
    """Probe DRM render nodes via `vainfo -a --display drm --device ...`, falling back to default output."""
    devices = []
    render_nodes = sorted(glob.glob("/dev/dri/renderD*"))
    for node in render_nodes:
        try:
            proc = subprocess.run(
                ["vainfo", "-a", "--display", "drm", "--device", node],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=8,
            )
            if proc.returncode == 0 and proc.stdout:
                parsed = parse_vainfo_output(proc.stdout)
                if parsed["va_api_version"] or parsed["profiles"]:
                    devices.append({
                        "device": node,
                        "label": _format_device_label(parsed["driver_version"], node),
                        "parsed": parsed,
                    })
        except Exception:
            continue

    if not devices:
        parsed = _read_vainfo_data()
        devices.append({
            "device": "",
            "label": _format_device_label(parsed["driver_version"], ""),
            "parsed": parsed,
        })
    return devices


def _populate_info_store(info_store: Gio.ListStore, parsed: dict) -> None:
    info_store.remove_all()
    profiles = parsed["profiles"]
    decoder_entries = [p for p in profiles if p["category"] == "decoder"]
    encoder_entries = [p for p in profiles if p["category"] == "encoder"]
    vpp_entries = [p for p in profiles if p["category"] == "vpp"]

    if parsed["va_api_version"]:
        info_store.append(ExpandDataObject("VA-API Version", parsed["va_api_version"]))
    if parsed["driver_version"]:
        info_store.append(ExpandDataObject("Driver Version", parsed["driver_version"]))

    for section_title, entries in (
        ("Supported Decoder Profiles", decoder_entries),
        ("Supported Encoder Profiles", encoder_entries),
        ("Video Processing Entrypoints", vpp_entries),
    ):
        parent = ExpandDataObject(section_title, str(len(entries)))
        for entry in entries:
            parent.children.append(
                ExpandDataObject(entry["profile"], entry["entrypoint"])
            )
        info_store.append(parent)


def _split_attr_values(attr_vals: list[str]) -> list[str]:
    """Expand multi-line or pipe-delimited attribute values into individual items."""
    items = []
    for raw in attr_vals:
        for part in raw.split("|"):
            token = part.strip()
            if token:
                items.append(token)
    return items


def _populate_config_attributes_store(store: Gio.ListStore, entries: list[dict]) -> None:
    store.remove_all()
    for entry in entries:
        pair_label = f"{entry['profile']}/{entry['entrypoint']}"
        attr_count = len(entry["attributes"])
        row = ExpandDataObject(pair_label, f"{attr_count} attributes")
        for attr_name, attr_vals in entry["attributes"]:
            expanded_vals = _split_attr_values(attr_vals)
            if len(expanded_vals) <= 1:
                row.children.append(
                    ExpandDataObject(attr_name, expanded_vals[0] if expanded_vals else "-")
                )
            else:
                attr_node = ExpandDataObject(attr_name, str(len(expanded_vals)))
                for val in expanded_vals:
                    attr_node.children.append(ExpandDataObject(val, ""))
                row.children.append(attr_node)
        store.append(row)


def _item_matches_query(item: ExpandDataObject, query: str) -> bool:
    if query in item.data.upper() or query in item.data2.upper():
        return True
    return any(_item_matches_query(child, query) for child in item.children)


def _build_supported_config_attributes_tab() -> tuple[Gtk.Box, Gio.ListStore]:
    """Create a searchable 2-column, 3-level tree view for VA-API profile/entrypoint config attributes."""
    container = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)

    column_view = Gtk.ColumnView()
    column_view.props.show_row_separators = True
    column_view.props.show_column_separators = False

    factory_lhs = Gtk.SignalListItemFactory()
    factory_lhs.connect("setup", setup_expander)
    factory_lhs.connect("bind", bind_expander)

    factory_rhs = Gtk.SignalListItemFactory()
    factory_rhs.connect("setup", setup)
    factory_rhs.connect("bind", bind1)

    store = Gio.ListStore.new(ExpandDataObject)
    search_entry = Gtk.SearchEntry()
    setMargin(search_entry, 0, 5, 0)
    search_entry.set_property("placeholder_text", "Type here to filter.....")

    def _do_filter(item, _filter_model):
        query = search_entry.get_text().strip().upper()
        if not query:
            return True
        return _item_matches_query(item, query)

    filter_model = Gtk.FilterListModel(model=store)
    custom_filter = Gtk.CustomFilter.new(_do_filter, filter_model)
    filter_model.set_filter(custom_filter)

    tree_model = Gtk.TreeListModel.new(filter_model, False, True, add_tree_node)
    selection = Gtk.SingleSelection()
    selection.set_model(tree_model)
    column_view.set_model(selection)

    col_lhs = Gtk.ColumnViewColumn.new("Profile / Attribute", factory_lhs)
    col_lhs.set_resizable(True)
    col_rhs = Gtk.ColumnViewColumn.new("Value", factory_rhs)
    col_rhs.set_expand(True)

    column_view.append_column(col_lhs)
    column_view.append_column(col_rhs)

    search_entry.connect("search-changed", lambda _entry: custom_filter.changed(Gtk.FilterChange.DIFFERENT))

    container.append(create_scrollbar(column_view))
    container.append(search_entry)
    return container, store


def vaapiinfo(tab2):
    """Build the VA-API tab UI from parsed `vainfo -a` output with multi-GPU device selection."""
    devices = discover_vaapi_devices()

    outer_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
    outer_box.set_vexpand(True)
    outer_box.set_hexpand(True)

    h_box = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 10)
    h_box.set_halign(Gtk.Align.CENTER)
    h_box.set_margin_top(10)
    h_box.set_margin_bottom(10)
    h_box.set_margin_start(10)

    device_label = Gtk.Label.new("Available Device(s) :")
    h_box.append(device_label)

    device_dropdown = Gtk.DropDown()
    device_dropdown.add_css_class(css_class="card")
    device_strings = Gtk.StringList.new([d["label"] for d in devices])
    device_dropdown.set_model(device_strings)
    device_dropdown.set_margin_start(10)
    h_box.append(device_dropdown)
    outer_box.append(h_box)

    split_view_container = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
    split_view_container.set_vexpand(True)
    split_view_container.set_hexpand(True)

    split_view = Adw.NavigationSplitView.new()
    split_view.set_vexpand(True)
    split_view.set_hexpand(True)

    sidebar_listbox = Gtk.ListBox.new()
    sidebar_listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
    sidebar_listbox.set_vexpand(True)
    sidebar_listbox.add_css_class(css_class="boxed-list")
    sidebar_listbox.add_css_class(css_class="sidebar")
    sidebar_listbox.set_show_separators(True)

    tabs = [
        "VA-API Information",
        "Supported Config Attributes",
    ]

    content_stack = Gtk.Stack.new()
    info_store = Gio.ListStore.new(ExpandDataObject)
    attr_tab, attr_store = _build_supported_config_attributes_tab()

    for tab_name in tabs:
        row = Gtk.ListBoxRow()
        label = Gtk.Label.new(tab_name)
        label.set_margin_top(10)
        label.set_margin_bottom(10)
        row.set_child(label)
        sidebar_listbox.append(row)

        content_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 10)

        if tab_name == "VA-API Information":
            info_column_view = Gtk.ColumnView()
            info_column_view.props.show_row_separators = True
            info_column_view.props.show_column_separators = False

            factory_lhs = Gtk.SignalListItemFactory()
            factory_lhs.connect("setup", setup_expander)
            factory_lhs.connect("bind", bind_expander)

            factory_rhs = Gtk.SignalListItemFactory()
            factory_rhs.connect("setup", setup)
            factory_rhs.connect("bind", bind1)

            info_model = Gtk.TreeListModel.new(info_store, False, True, add_tree_node)
            info_selection = Gtk.SingleSelection()
            info_selection.set_model(info_model)
            info_column_view.set_model(info_selection)

            col_lhs = Gtk.ColumnViewColumn.new("VA-API Information", factory_lhs)
            col_lhs.set_resizable(True)
            col_rhs = Gtk.ColumnViewColumn.new("Details", factory_rhs)
            col_rhs.set_expand(True)
            info_column_view.append_column(col_lhs)
            info_column_view.append_column(col_rhs)

            content_box.append(create_scrollbar(info_column_view))

        elif tab_name == "Supported Config Attributes":
            content_box.append(attr_tab)

        content_stack.add_titled(content_box, tab_name.replace(" ", "-").lower(), tab_name)

    def _apply_device(index: int):
        if 0 <= index < len(devices):
            parsed = devices[index]["parsed"]
            _populate_info_store(info_store, parsed)
            _populate_config_attributes_store(attr_store, parsed["profiles"])

    def _on_device_changed(dropdown, _pspec):
        _apply_device(dropdown.get_selected())

    device_dropdown.connect("notify::selected", _on_device_changed)
    _apply_device(0)

    sidebar_scrolled_window = Gtk.ScrolledWindow.new()
    sidebar_scrolled_window.set_child(sidebar_listbox)

    def on_row_activated(_listbox, row):
        tab_label = row.get_child()
        child_name = tab_label.get_label().replace(" ", "-").lower()
        content_stack.set_visible_child_name(child_name)

    sidebar_listbox.connect("row-activated", on_row_activated)
    sidebar_listbox.select_row(sidebar_listbox.get_row_at_index(0))

    sidebar_page = Adw.NavigationPage.new(sidebar_scrolled_window, "Sidebar")
    content_page = Adw.NavigationPage.new(content_stack, "Content")

    split_view.set_sidebar(sidebar_page)
    split_view.set_content(content_page)
    split_view_container.append(split_view)
    outer_box.append(split_view_container)

    tab2.append(outer_box)
    return tab2
