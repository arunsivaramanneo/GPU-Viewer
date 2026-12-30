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
    getGpuImage,
    setMargin,
    setup,
    setup_expander,
)
from OpenGLViewer import get_gpuz_vendor_logo_pixbuf
import const

gi.require_version("Gtk", "4.0")
from gi.repository import Adw, GdkPixbuf, Gio, Gtk, Pango

Adw.init()

_DECODE_ENTRYPOINTS = (
    "VAEntrypointVLD",
    "VAEntrypointIDCT",
    "VAEntrypointMoComp",
    "VAEntrypointDeblocking",
)

_ENCODE_ENTRYPOINTS = (
    "VAEntrypointEncSlice",
    "VAEntrypointEncSliceLP",
    "VAEntrypointEncPicture",
    "VAEntrypointFEI",
    "VAEntrypointStats",
)

_VPP_ENTRYPOINTS = (
    "VAEntrypointVideoProc",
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
    if entrypoint in _ENCODE_ENTRYPOINTS or "Enc" in entrypoint:
        return "encoder"
    if entrypoint in _VPP_ENTRYPOINTS or "VideoProc" in entrypoint:
        return "vpp"
    return "other"


def split_profiles_by_category(profiles: list[dict]) -> dict[str, list[dict]]:
    """Group parsed VA-API profile/entrypoint entries into decoder, encoder, vpp, and other."""
    grouped = {
        "decoder": [],
        "encoder": [],
        "vpp": [],
        "other": [],
    }
    for entry in profiles or []:
        category = entry.get("category") or _categorize_entrypoint(entry.get("entrypoint", ""))
        if category not in grouped:
            category = "other"
        grouped[category].append(entry)
    return grouped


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
            # Some drivers (notably libva-nvidia-driver / NVDEC) cause `vainfo -a` to omit
            # trailing newlines after empty attributes, concatenating multiple
            # `VAConfigAttrib... : ...` pairs onto a single line. Split them cleanly.
            if "VAConfigAttrib" in stripped and ":" in stripped:
                segments = [
                    seg.strip()
                    for seg in re.split(r"(?=VAConfigAttrib\w+\s*:)", stripped)
                    if seg.strip()
                ]
                if segments and all(
                    ":" in seg and seg.split(":", 1)[0].strip().startswith("VAConfigAttrib")
                    for seg in segments
                ):
                    for seg in segments:
                        _flush_attribute()
                        attr_key, attr_val = seg.split(":", 1)
                        current_attr_name = attr_key.strip()
                        val_clean = attr_val.strip()
                        current_attr_values = [val_clean] if val_clean else []
                    continue
            if current_attr_name is not None:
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


def _get_render_node_pci_info(device_path: str) -> dict:
    """Read PCI address, vendor ID, and device ID for a DRM render node."""
    info = {
        "pci_address": "",
        "vendor_id": "",
        "device_id": "",
    }
    if not device_path:
        return info
    node_name = os.path.basename(device_path)
    sysfs_dev = f"/sys/class/drm/{node_name}/device"
    if not os.path.isdir(sysfs_dev):
        return info
    try:
        info["pci_address"] = os.path.basename(os.path.realpath(sysfs_dev))
    except Exception:
        pass
    for key, filename in (("vendor_id", "vendor"), ("device_id", "device")):
        path = os.path.join(sysfs_dev, filename)
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    info[key] = f.read().strip()
            except Exception:
                pass
    return info


def _normalize_pci_address(value: str) -> str:
    """Normalize a PCI BDF address to lowercase without optional domain prefix mismatch."""
    raw = str(value or "").strip().lower()
    if not raw:
        return ""
    match = re.search(r"(?:[0-9a-f]{4}:)?([0-9a-f]{2}:[0-9a-f]{2}\.[0-9a-f])", raw)
    return match.group(1) if match else raw


def _parse_hex_id(value) -> int | None:
    raw = str(value or "").strip().lower()
    if not raw:
        return None
    try:
        return int(raw, 16)
    except ValueError:
        return None


def match_vaapi_device_for_gpu(devices: list[dict], gpu: dict) -> dict | None:
    """Return the VA-API device entry matching the given GPU dict, or None."""
    if not devices or not gpu:
        return None

    gpu_pci = _normalize_pci_address(gpu.get("pci_address", ""))
    gpu_vendor = _parse_hex_id(gpu.get("vendor_id", ""))
    gpu_device = _parse_hex_id(gpu.get("device_id", ""))

    # 1. Exact normalized PCI address match (most reliable on multi-GPU systems)
    if gpu_pci:
        for dev in devices:
            dev_pci = _normalize_pci_address(dev.get("pci_address", ""))
            if dev_pci and dev_pci == gpu_pci:
                return dev

    # 2. Exact vendor/device ID match when PCI addresses do not conflict
    if gpu_vendor is not None and gpu_device is not None:
        for dev in devices:
            dev_pci = _normalize_pci_address(dev.get("pci_address", ""))
            if gpu_pci and dev_pci and dev_pci != gpu_pci:
                continue
            if (
                _parse_hex_id(dev.get("vendor_id", "")) == gpu_vendor
                and _parse_hex_id(dev.get("device_id", "")) == gpu_device
            ):
                return dev

    # 3. Single fallback entry without any render-node metadata
    if len(devices) == 1:
        only = devices[0]
        if not only.get("device") and not only.get("pci_address") and not only.get("vendor_id"):
            return only

    return None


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
                    pci_info = _get_render_node_pci_info(node)
                    devices.append({
                        "device": node,
                        "label": _format_device_label(parsed["driver_version"], node),
                        "pci_address": pci_info["pci_address"],
                        "vendor_id": pci_info["vendor_id"],
                        "device_id": pci_info["device_id"],
                        "parsed": parsed,
                    })
        except Exception:
            continue

    if not devices:
        parsed = _read_vainfo_data()
        devices.append({
            "device": "",
            "label": _format_device_label(parsed["driver_version"], ""),
            "pci_address": "",
            "vendor_id": "",
            "device_id": "",
            "parsed": parsed,
        })
    return devices


def _populate_info_store(info_store: Gio.ListStore, parsed: dict) -> None:
    info_store.remove_all()
    grouped = split_profiles_by_category(parsed["profiles"])

    if parsed["va_api_version"]:
        info_store.append(ExpandDataObject("VA-API Version", parsed["va_api_version"]))
    if parsed["driver_version"]:
        info_store.append(ExpandDataObject("Driver Version", parsed["driver_version"]))

    sections = [
        ("Supported Decoder Profiles", grouped["decoder"]),
        ("Supported Encoder Profiles", grouped["encoder"]),
        ("Video Processing Entrypoints", grouped["vpp"]),
    ]
    if grouped["other"]:
        sections.append(("Other Entrypoints", grouped["other"]))

    for section_title, entries in sections:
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
        row = ExpandDataObject(pair_label, str(len(entry["attributes"])))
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


def _build_config_attributes_tab(
    lhs_title: str = "Profile / Attribute",
    placeholder: str = "Type here to filter.....",
    empty_message: str = "No entries supported on this device.",
) -> tuple[Gtk.Stack, Gio.ListStore]:
    """Create a searchable 2-column, 3-level tree view with an empty state placeholder."""
    stack = Gtk.Stack.new()
    stack.set_vexpand(True)
    stack.set_hexpand(True)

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
    search_entry.set_property("placeholder_text", placeholder)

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

    col_lhs = Gtk.ColumnViewColumn.new(lhs_title, factory_lhs)
    col_lhs.set_resizable(True)
    col_rhs = Gtk.ColumnViewColumn.new("Value", factory_rhs)
    col_rhs.set_expand(True)

    column_view.append_column(col_lhs)
    column_view.append_column(col_rhs)

    search_entry.connect("search-changed", lambda _entry: custom_filter.changed(Gtk.FilterChange.DIFFERENT))

    container.append(create_scrollbar(column_view))
    container.append(search_entry)

    empty_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 8)
    empty_box.set_valign(Gtk.Align.CENTER)
    empty_box.set_halign(Gtk.Align.CENTER)
    empty_box.set_vexpand(True)
    empty_label = Gtk.Label.new(empty_message)
    empty_label.add_css_class("dim-label")
    empty_box.append(empty_label)

    stack.add_named(container, "content")
    stack.add_named(empty_box, "empty")
    stack.set_visible_child_name("empty")
    return stack, store


def _get_device_logo_pixbuf(device: dict):
    """Return a vendor logo pixbuf matching the VA-API device label or PCI vendor ID."""
    hint = device.get("label", "")
    vendor_id = str(device.get("vendor_id", "")).strip().lower()
    if vendor_id == "0x1002":
        hint = f"{hint} AMD"
    elif vendor_id == "0x10de":
        hint = f"{hint} NVIDIA"
    elif vendor_id == "0x8086":
        hint = f"{hint} Intel"
    pixbuf = get_gpuz_vendor_logo_pixbuf(hint) or getGpuImage(hint)
    if pixbuf is not None:
        return pixbuf
    try:
        return GdkPixbuf.Pixbuf.new_from_file_at_size(const.APP_LOGO_PNG, 76, 76)
    except Exception:
        return None


def vaapiinfo(tab2):
    """Build the VA-API tab UI from parsed `vainfo -a` output with multi-GPU device selection."""
    devices = discover_vaapi_devices()

    outer_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
    outer_box.set_vexpand(True)
    outer_box.set_hexpand(True)

    top_box = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 10)
    top_box.set_halign(Gtk.Align.CENTER)
    top_box.set_margin_top(16)
    top_box.set_margin_bottom(8)
    top_box.set_margin_start(12)
    top_box.set_margin_end(12)

    h_box = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 12)
    h_box.set_halign(Gtk.Align.CENTER)

    image_renderer = Gtk.Image()
    image_renderer.set_pixel_size(38)
    image_renderer.set_valign(Gtk.Align.START)
    initial_pixbuf = _get_device_logo_pixbuf(devices[0]) if devices else None
    if initial_pixbuf is not None:
        image_renderer.set_from_pixbuf(initial_pixbuf)
    h_box.append(image_renderer)

    device_dropdown = Gtk.DropDown()
    device_dropdown.set_halign(Gtk.Align.START)
    device_strings = Gtk.StringList.new([d["label"] for d in devices])
    device_dropdown.set_model(device_strings)

    device_subtitle_label = Gtk.Label.new("")
    device_subtitle_label.add_css_class("caption")
    device_subtitle_label.add_css_class("dim-label")
    device_subtitle_label.set_xalign(0.0)
    device_subtitle_label.set_halign(Gtk.Align.START)
    device_subtitle_label.set_ellipsize(Pango.EllipsizeMode.END)
    device_subtitle_label.set_visible(False)

    dropdown_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 3)
    dropdown_box.set_valign(Gtk.Align.CENTER)
    dropdown_box.append(device_dropdown)
    dropdown_box.append(device_subtitle_label)
    h_box.append(dropdown_box)

    top_box.append(h_box)
    outer_box.append(top_box)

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
        "Decoder Profiles",
        "Encoder Profiles",
        "Video Processing",
    ]

    content_stack = Gtk.Stack.new()
    info_store = Gio.ListStore.new(ExpandDataObject)
    decoder_tab, decoder_store = _build_config_attributes_tab(
        lhs_title="Decoder Profile / Attribute",
        placeholder="Filter decoder profiles & attributes…",
        empty_message="No decoder profiles supported on this device.",
    )
    encoder_tab, encoder_store = _build_config_attributes_tab(
        lhs_title="Encoder Profile / Attribute",
        placeholder="Filter encoder profiles & attributes…",
        empty_message="No encoder profiles supported on this device.",
    )
    vpp_tab, vpp_store = _build_config_attributes_tab(
        lhs_title="Entrypoint / Attribute",
        placeholder="Filter video processing attributes…",
        empty_message="No video processing entrypoints supported on this device.",
    )
    category_tabs = {
        "Decoder Profiles": ("decoder", decoder_tab, decoder_store),
        "Encoder Profiles": ("encoder", encoder_tab, encoder_store),
        "Video Processing": ("vpp", vpp_tab, vpp_store),
    }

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

        elif tab_name in category_tabs:
            _, tab_widget, _ = category_tabs[tab_name]
            content_box.append(tab_widget)

        content_stack.add_titled(content_box, tab_name.replace(" ", "-").lower(), tab_name)

    def _apply_device(index: int):
        if 0 <= index < len(devices):
            device = devices[index]
            parsed = device["parsed"]
            grouped = split_profiles_by_category(parsed["profiles"])
            _populate_info_store(info_store, parsed)
            for category, tab_widget, tab_store in category_tabs.values():
                entries = grouped[category]
                _populate_config_attributes_store(tab_store, entries)
                tab_widget.set_visible_child_name("content" if entries else "empty")

            pixbuf = _get_device_logo_pixbuf(device)
            if pixbuf is not None:
                image_renderer.set_from_pixbuf(pixbuf)

            subtitle_parts = []
            if parsed.get("va_api_version"):
                subtitle_parts.append(f"VA-API {parsed['va_api_version']}")
            if device.get("device"):
                subtitle_parts.append(device["device"])
            subtitle_text = " • ".join(subtitle_parts)
            device_subtitle_label.set_text(subtitle_text)
            device_subtitle_label.set_visible(bool(subtitle_text))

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
