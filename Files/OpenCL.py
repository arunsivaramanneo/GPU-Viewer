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

import gi
import  const
import subprocess
import re
import Filenames

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk,Gio,Adw,GdkPixbuf

from Common import setup_expander, create_scrollbar, bind_expander,setMargin, setup,bind1, ExpandDataObject,add_tree_node,getGpuImage
from OpenGLViewer import get_gpuz_vendor_logo_pixbuf

platformDetailsHeader = ["Platform Information ", "Details "]
deviceDetailsHeader = ["Device Information ", "Details "]
deviceMemoryImageHeader = ["Device Information ", "Details "]


class ClinfoParser:
    def __init__(self, output=None):
        self.platforms = []
        self.icd_loader_properties = []
        if output is not None:
            self.platforms = self.parse(output)
        else:
            self.fetch_data()

    def fetch_data(self):
        # Fix #3: Re-use the clinfo output file already written by
        # isOpenclSupported() in gpu_viewer.py — avoids a redundant
        # clinfo subprocess on every startup.
        try:
            with open(Filenames.opencl_output_file, "r") as f:
                output = f.read()
            if not output.strip():
                raise ValueError("clinfo output file is empty")
            self.platforms = self.parse(output)
        except Exception as e:
            print(f"Error reading clinfo output: {e}")
            # Fallback: run clinfo -a directly if the file is missing/empty
            try:
                output = subprocess.check_output(["clinfo", "-a"], universal_newlines=True)
                self.platforms = self.parse(output)
            except Exception as e2:
                print(f"Error running clinfo fallback: {e2}")
                self.platforms = []

    def parse(self, output):
        platforms = []
        platform_map = {}
        self.icd_loader_properties = []
        current_platform = None
        current_device = None
        pending_device_id = None
        mode = "START"
        
        lines = output.splitlines()
        for line in lines:
            if not line.strip(): continue
            indent = len(line) - len(line.lstrip())
            content = line.strip()
            
            if indent == 0:
                if "Number of platforms" in content:
                    mode = "PLATFORM"
                elif "Number of devices" in content:
                    mode = "DEVICE"
                    current_device = None
                    pending_device_id = None
                elif "ICD loader properties" in content:
                    mode = "ICD"
                    current_device = None
                    pending_device_id = None
                elif "NULL platform behavior" in content:
                    mode = "STOP"
                continue

            if mode == "STOP" or mode == "START":
                continue

            # Split key and value (usually separated by multiple spaces)
            if "  " in content:
                parts = re.split(r'\s{2,}', content, maxsplit=1)
                key = parts[0].strip()
                value = parts[1].strip()
            elif " 0x" in content:
                parts = content.split(" 0x", 1)
                key = parts[0].strip()
                value = "0x" + parts[1].strip()
            else:
                key = content
                value = ""

            if indent == 2:
                if key == "Platform Name":
                    pending_device_id = None
                    if value not in platform_map:
                        current_platform = {"name": value, "properties": [], "devices": []}
                        platforms.append(current_platform)
                        platform_map[value] = current_platform
                    else:
                        current_platform = platform_map[value]
                    continue
                
                if mode == "ICD":
                    if not any(p[0] == key for p in self.icd_loader_properties):
                        self.icd_loader_properties.append((key, value))
                elif mode == "PLATFORM" and current_platform:
                    # Avoid duplicate properties if clinfo repeats platform block
                    if not any(p[0] == key for p in current_platform["properties"]):
                        current_platform["properties"].append((key, value, []))
                elif mode == "DEVICE" and current_platform:
                    if key == "Device ID (this run)":
                        pending_device_id = (key, value, [])
                    elif key == "Device Name":
                        current_device = {"name": value, "properties": []}
                        if pending_device_id is not None:
                            current_device["properties"].append(pending_device_id)
                            pending_device_id = None
                        current_platform["devices"].append(current_device)
                    elif current_device:
                        current_device["properties"].append((key, value, []))
            elif indent > 2:
                # Sub-property of the last property
                if current_device and current_device["properties"]:
                    current_device["properties"][-1][2].append((key, value))
                elif current_platform and current_platform["properties"]:
                    current_platform["properties"][-1][2].append((key, value))
                    
        valid_platforms = [p for p in platforms if p.get("devices")]
        if self.icd_loader_properties:
            for plat in valid_platforms:
                if not any(p[0] == "ICD loader properties" for p in plat["properties"]):
                    plat["properties"].append(
                        ("ICD loader properties", "", list(self.icd_loader_properties))
                    )
        return valid_platforms

def openCL(self, tab, preloaded_platforms=None):
    gpu_index_map = []
    self.opencl_gpu_index_map = gpu_index_map
    if preloaded_platforms is not None:
        oclPlatforms = preloaded_platforms
    else:
        parser = ClinfoParser()
        oclPlatforms = parser.platforms
    self.opencl_platforms = oclPlatforms
    platformDetails_Store = Gio.ListStore.new(ExpandDataObject)
    PlatformExtensionDetails_Store = Gio.ListStore.new(ExpandDataObject)
    DeviceDetails_Store = Gio.ListStore.new(ExpandDataObject)
    DeviceExtensionDetails_Store = Gio.ListStore.new(ExpandDataObject)
    DeviceMemoryImage_store = Gio.ListStore.new(ExpandDataObject)
    DeviceVector_store = Gio.ListStore.new(ExpandDataObject)
    DeviceQueueExecution_store = Gio.ListStore.new(ExpandDataObject)


    def getPlatformNames():
        return [p["name"] for p in oclPlatforms]

    def selectDevice(dropdown,dummy):
        selected =dropdown.props.selected_item
        DeviceDetails_Store.remove_all()
        DeviceExtensionDetails_Store.remove_all()
        DeviceMemoryImage_store.remove_all()
        DeviceVector_store.remove_all()
        DeviceQueueExecution_store.remove_all()
        value = 0
        if selected is not None:
            value = dropdown.props.selected
            if value == Gtk.INVALID_LIST_POSITION:
                value = 0
            real_idx = gpu_index_map[value] if len(gpu_index_map) > value else value
            getDeviceDetails(real_idx)
            refresh_extensions()
            getDeviceMemoryImageDetails(real_idx)
            getDeviceVectorDetails(real_idx)
            getDeviceQueueExecutionCapabilities(real_idx)
        
            gpu_image = get_gpuz_vendor_logo_pixbuf(selected.get_string()) or getGpuImage(selected.get_string())
            if gpu_image is not None and image_renderer is not None:
                image_renderer.set_from_pixbuf(gpu_image)


    def getDeviceNames(value):
        if value >= len(oclPlatforms): return
        
        platform = oclPlatforms[value]
        Devices_list = Gtk.StringList()
        
        oclDeviceNames = [d["name"] for d in platform["devices"]]

        gpu_index_map.clear()
        unique_names = []
        for i, name in enumerate(oclDeviceNames):
            # Keep unique names for dropdown but map back to original index
            if name not in unique_names:
                unique_names.append(name)
                gpu_index_map.append(i)
                Devices_list.append(name)

        Devices_dropdown.set_model(Devices_list)
        if len(unique_names) > 0:
            Devices_dropdown.set_selected(0)
            selectDevice(Devices_dropdown, None)

    def _has_extension_entries(props):
        for _key, value, children in props or []:
            if children:
                return True
            cleaned = (value or "").strip().lower()
            if cleaned and cleaned not in ("n/a", "none", "(none)"):
                return True
        return False

    def _select_extension_props(with_version_props, fallback_props):
        if _has_extension_entries(with_version_props):
            return with_version_props
        return fallback_props
    self.opencl_select_extension_props = _select_extension_props

    def get_platform_categories(platform_idx):
        if platform_idx >= len(oclPlatforms): return None
        platform = oclPlatforms[platform_idx]
        categories = {
            "Platform Information": [],
            "Platform Extensions": [],
            "Platform Extensions with Version": [],
        }
        for key, value, children in platform["properties"]:
            if "Platform Extensions with Version" in key:
                categories["Platform Extensions with Version"].append((key, value, children))
                continue
            if "Platform Extensions" in key and "function suffix" not in key.lower():
                categories["Platform Extensions"].append((key, value, children))
                continue
            categories["Platform Information"].append((key, value, children))
        return categories
    self.opencl_get_platform_categories = get_platform_categories

    def getPlatfromDetails(value):
        if value >= len(oclPlatforms): return
        cats = get_platform_categories(value)
        if cats:
            populate_store(platformDetails_Store, cats["Platform Information"])
            ext_props = _select_extension_props(
                cats["Platform Extensions with Version"],
                cats["Platform Extensions"],
            )
            populate_store(PlatformExtensionDetails_Store, ext_props, skip_top=True)

    def get_device_categories(platform_idx, device_idx):
        if platform_idx >= len(oclPlatforms): return None
        platform = oclPlatforms[platform_idx]
        if device_idx >= len(platform["devices"]): return None
        device = platform["devices"][device_idx]
        
        categories = {
            "Device Information": [],
            "Device Extensions": [],
            "Device Extensions with Version": [],
            "Device Memory & Image Information": [],
            "Queue & Execution Capabilities": [],
            "Device Vector Information": []
        }
        
        current_cat = "Device Information"
        for key, value, children in device["properties"]:
            # Skip redundant platform info in device section
            if key == "Platform Name" or key == "Platform Vendor":
                continue

            if "Device Extensions with Version" in key:
                categories["Device Extensions with Version"].append((key, value, children))
                continue
            if "Device Extensions" in key:
                categories["Device Extensions"].append((key, value, children))
                continue
            
            if "Preferred / native vector sizes" in key:
                current_cat = "Device Vector Information"
            elif "Address bits" in key or "Max alignment" in key:
                current_cat = "Device Memory & Image Information"
            elif "Queue properties" in key or "Execution capabilities" in key or "Device enqueue" in key:
                current_cat = "Queue & Execution Capabilities"
                
            categories[current_cat].append((key, value, children))
        return categories
    self.opencl_get_device_categories = get_device_categories

    def populate_store(store, props, skip_top=False, add_children=True):
        store.remove_all()
        for key, value, children in props:
            is_expandable_list = (
                "Extensions" in key
                or "Built-in kernels" in key
                or "Atomic" in key
                or "features" in key
                or "all versions" in key
                or "USM" in key
                or "with version" in key
                or key in ("SPIR-V extensions", "SPIR-V capabilities", "SPIRV extensions", "SPIRV capabilities")
            )
            if is_expandable_list and "n/a" not in value.lower():
                # Handle long lists as expandable
                all_children = []
                if value:
                    if "with Version" in key or "with version" in key or "features" in key or "all versions" in key or "IL" in key or key in ("SPIR-V extensions", "SPIR-V capabilities", "SPIRV extensions", "SPIRV capabilities"):
                        if "  " in value:
                            parts = re.split(r'\s{2,}', value, maxsplit=1)
                            all_children.append(ExpandDataObject(parts[0].strip(), parts[1].strip()))
                        elif " 0x" in value:
                            parts = value.split(" 0x", 1)
                            all_children.append(ExpandDataObject(parts[0].strip(), "0x" + parts[1].strip()))
                        elif " (" in value:
                            parts = value.split(" (", 1)
                            all_children.append(ExpandDataObject(parts[0].strip(), "(" + parts[1].strip()))
                        else:
                            all_children.append(ExpandDataObject(value.strip(), ""))
                    elif "Extensions" in key:
                        for ext in value.split():
                            all_children.append(ExpandDataObject(ext, ""))
                    elif "Atomic" in key or "USM" in key:
                        for item in value.split(','):
                            all_children.append(ExpandDataObject(item.strip(), ""))
                    else:
                        for item in value.split(';'):
                            all_children.append(ExpandDataObject(item.strip(), ""))
                
                # Add versioned children if any
                for sub_key, sub_val in children:
                    all_children.append(ExpandDataObject(sub_key, sub_val))
                
                if skip_top:
                    for child in all_children:
                        store.append(child)
                else:
                    toprow = ExpandDataObject(key, str(len(all_children)))
                    if add_children:
                        toprow.children = all_children
                    store.append(toprow)
            else:
                toprow = ExpandDataObject(key, value)
                spirv_keys = {"SPIR-V extensions", "SPIR-V capabilities", "SPIRV extensions", "SPIRV capabilities"}
                il_keys = {"IL version", "ILs with version"}
                index = 0
                while index < len(children):
                    sub_key, sub_val = children[index][:2]

                    if sub_key in il_keys:
                        all_children = []
                        if sub_key == "IL version" and sub_val:
                            for il_value in sub_val.split():
                                all_children.append(ExpandDataObject(il_value, ""))
                        elif sub_key == "ILs with version":
                            if sub_val:
                                parts = re.split(r'\s{2,}', sub_val, maxsplit=1)
                                if len(parts) == 2:
                                    all_children.append(ExpandDataObject(parts[0].strip(), parts[1].strip()))
                                else:
                                    all_children.append(ExpandDataObject(sub_val.strip(), ""))

                            index += 1
                            while index < len(children) and children[index][0] == "SPIR-V":
                                il_val = children[index][1]
                                all_children.append(ExpandDataObject("SPIR-V", il_val.strip()))
                                index += 1

                        if sub_key == "IL version":
                            il_row = ExpandDataObject(sub_key, str(len(all_children)))
                            il_row.children = all_children
                            toprow.children.append(il_row)
                            index += 1
                        else:
                            il_row = ExpandDataObject(sub_key, str(len(all_children)))
                            il_row.children = all_children
                            toprow.children.append(il_row)

                    elif sub_key in spirv_keys:
                        section_children = []
                        index += 1
                        while index < len(children):
                            next_key = children[index][0]
                            if next_key in spirv_keys:
                                break
                            section_children.append((children[index][0], children[index][1]))
                            index += 1

                        all_children = []
                        if sub_val:
                            if " (" in sub_val and "capabilities" in sub_key.lower():
                                left, right = sub_val.split(" (", 1)
                                all_children.append(ExpandDataObject(left.strip(), "(" + right.strip()))
                            else:
                                all_children.append(ExpandDataObject(sub_val.strip(), ""))
                        for child_key, child_val in section_children:
                            if "capabilities" in sub_key.lower() and not child_val and " (" in child_key:
                                left, right = child_key.split(" (", 1)
                                all_children.append(ExpandDataObject(left.strip(), "(" + right.strip()))
                            elif " (" in child_val and "capabilities" in sub_key.lower():
                                left, right = child_val.split(" (", 1)
                                all_children.append(ExpandDataObject(left.strip(), "(" + right.strip()))
                            else:
                                all_children.append(ExpandDataObject(child_key, child_val))

                        spirv_row = ExpandDataObject(sub_key, str(len(all_children)))
                        spirv_row.children = all_children
                        toprow.children.append(spirv_row)
                    else:
                        toprow.children.append(ExpandDataObject(sub_key, sub_val))
                        index += 1
                store.append(toprow)

    def getDeviceDetails(value):
        platform_idx = platform_dropdown.props.selected
        if platform_idx == Gtk.INVALID_LIST_POSITION or platform_idx < 0:
            platform_idx = 0
        cats = get_device_categories(platform_idx, value)
        if cats:
            populate_store(DeviceDetails_Store, cats["Device Information"])

    def getDeviceMemoryImageDetails(value):
        platform_idx = platform_dropdown.props.selected
        if platform_idx == Gtk.INVALID_LIST_POSITION or platform_idx < 0:
            platform_idx = 0
        cats = get_device_categories(platform_idx, value)
        if cats:
            populate_store(DeviceMemoryImage_store, cats["Device Memory & Image Information"])

    def getDeviceVectorDetails(value):
        platform_idx = platform_dropdown.props.selected
        if platform_idx == Gtk.INVALID_LIST_POSITION or platform_idx < 0:
            platform_idx = 0
        cats = get_device_categories(platform_idx, value)
        if cats:
            populate_store(DeviceVector_store, cats["Device Vector Information"])

    def getDeviceExtensionDetails(value):
        platform_idx = platform_dropdown.props.selected
        if platform_idx == Gtk.INVALID_LIST_POSITION or platform_idx < 0:
            platform_idx = 0
        cats = get_device_categories(platform_idx, value)
        if cats:
            ext_props = _select_extension_props(
                cats["Device Extensions with Version"],
                cats["Device Extensions"],
            )
            populate_store(DeviceExtensionDetails_Store, ext_props, skip_top=True)

    def refresh_extensions():
        if Devices_dropdown.props.selected == Gtk.INVALID_LIST_POSITION:
            return
        real_idx = gpu_index_map[Devices_dropdown.props.selected] if len(gpu_index_map) > Devices_dropdown.props.selected else Devices_dropdown.props.selected
        getDeviceExtensionDetails(real_idx)

    def getDeviceQueueExecutionCapabilities(value):
        platform_idx = platform_dropdown.props.selected
        if platform_idx == Gtk.INVALID_LIST_POSITION or platform_idx < 0:
            platform_idx = 0
        cats = get_device_categories(platform_idx, value)
        if cats:
            populate_store(DeviceQueueExecution_store, cats["Queue & Execution Capabilities"])

    def selectPlatform(dropdown,dummy):
        selected = dropdown.props.selected_item
        value = dropdown.props.selected
        if value == Gtk.INVALID_LIST_POSITION or value < 0:
            value = 0
        getDeviceNames(value)
        getPlatfromDetails(value)

#        gpu_image = getGpuImage(gpu_list[text])
#        image_renderer.set_pixbuf(gpu_image)

    #    os.system("rm /tmp/gpu-viewer/ocl*.txt")

    split_view_container = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
    split_view_container.set_vexpand(True)
    split_view_container.set_hexpand(True)

    split_view = Adw.NavigationSplitView.new()
    split_view.set_vexpand(True)
    split_view.set_hexpand(True)

    sidebar_vbox = Gtk.Box.new(Gtk.Orientation.VERTICAL, 0)
    sidebar_vbox.set_vexpand(True)

    tabs = [
        "Platform Information", "Platform Extensions", "Device Information",
        "Device Extensions", " Memory & Image\n\tInformation",
        "Queue & Execution\n\tCapabilities", "Vector Information"
    ]

    sidebar_groups = [
        ("PLATFORM", ["Platform Information", "Platform Extensions"]),
        ("DEVICE", ["Device Information", "Device Extensions"]),
        ("DEVICE CAPABILITIES", [
            " Memory & Image\n\tInformation",
            "Queue & Execution\n\tCapabilities",
            "Vector Information",
        ]),
    ]
    sidebar_listboxes = []
    for section_title, row_labels in sidebar_groups:
        heading = Gtk.Label.new(section_title)
        heading.add_css_class("heading")
        heading.set_halign(Gtk.Align.FILL)
        heading.set_hexpand(True)
        heading.set_xalign(0.5)
        heading.set_wrap(True)
        heading.set_margin_top(10)
        heading.set_margin_bottom(6)
        sidebar_vbox.append(heading)

        group_listbox = Gtk.ListBox.new()
        group_listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        group_listbox.add_css_class("boxed-list")
        group_listbox.add_css_class("sidebar")
        group_listbox.set_show_separators(True)
        for row_label in row_labels:
            row = Gtk.ListBoxRow()
            label = Gtk.Label.new(row_label)
            label.set_halign(Gtk.Align.FILL)
            label.set_hexpand(True)
            label.set_xalign(0.5)
            label.set_wrap(True)
            label.set_margin_top(6)
            label.set_margin_bottom(6)
            label.set_valign(Gtk.Align.CENTER)
            row.set_child(label)
            group_listbox.append(row)
        sidebar_listboxes.append(group_listbox)
        sidebar_vbox.append(group_listbox)

    content_stack = Gtk.Stack.new()
    self.opencl_content_stack = content_stack

    # Create the content pages for each tab and add them to the stack
    for tab_name in tabs:
        # Create a box for the content of this specific tab
        content_box = Gtk.Box.new(Gtk.Orientation.VERTICAL, 10)

        if "Platform Information" in tab_name:

                platformColumnView = Gtk.ColumnView()
                platformColumnView.props.show_row_separators = True
                platformColumnView.props.show_column_separators = False

                factory_platform = Gtk.SignalListItemFactory()
                factory_platform.connect("setup",setup_expander)
                factory_platform.connect("bind",bind_expander)

                factory_platform_value = Gtk.SignalListItemFactory()
                factory_platform_value.connect("setup",setup)
                factory_platform_value.connect("bind",bind1)

                platformSelection = Gtk.SingleSelection()
                # Store already initialized at top

                platformModel = Gtk.TreeListModel.new(platformDetails_Store,False,True,add_tree_node)
                platformSelection.set_model(platformModel)

                platformColumnView.set_model(platformSelection)

                platformColumnLhs = Gtk.ColumnViewColumn.new("Platform Information",factory_platform)
                platformColumnLhs.set_resizable(True)
                platformColumnRhs = Gtk.ColumnViewColumn.new("Details",factory_platform_value)
                platformColumnRhs.set_expand(True)

                platformColumnView.append_column(platformColumnLhs)
                platformColumnView.append_column(platformColumnRhs)

                platformScrollbar = create_scrollbar(platformColumnView)
                platformScrollbar.set_vexpand(True)

                content_box.append(platformScrollbar)
        elif tab_name == "Platform Extensions":
                platformExtensionColumnView = Gtk.ColumnView()
                platformExtensionColumnView.props.show_row_separators = True
                platformExtensionColumnView.props.show_column_separators = False

                factory_platform_extension = Gtk.SignalListItemFactory()
                factory_platform_extension.connect("setup",setup_expander)
                factory_platform_extension.connect("bind",bind_expander)

                factory_platform_extension_value = Gtk.SignalListItemFactory()
                factory_platform_extension_value.connect("setup",setup)
                factory_platform_extension_value.connect("bind",bind1)

                platformExtensionSelection = Gtk.SingleSelection()

                plat_ext_search_entry = Gtk.SearchEntry()
                plat_ext_search_entry.set_property("placeholder-text", "Search extensions...")
                plat_ext_search_entry.add_css_class(css_class='toolbar')
                setMargin(plat_ext_search_entry, 10, 10, 10)

                def plat_ext_filter_func(item, data, entry=plat_ext_search_entry):
                    search_text = entry.get_text().lower()
                    if not search_text:
                        return True
                    return search_text in item.data.lower() or search_text in item.data2.lower()

                plat_ext_filter_model = Gtk.FilterListModel.new(model=PlatformExtensionDetails_Store)
                plat_ext_custom_filter = Gtk.CustomFilter.new(plat_ext_filter_func, None)
                plat_ext_filter_model.set_filter(plat_ext_custom_filter)

                plat_ext_search_entry.connect("search-changed", lambda w, cf=plat_ext_custom_filter: cf.changed(Gtk.FilterChange.DIFFERENT))

                platformExtensionModel = Gtk.TreeListModel.new(plat_ext_filter_model, False, True, add_tree_node)
                platformExtensionSelection.set_model(platformExtensionModel)

                platformExtensionColumnView.set_model(platformExtensionSelection)

                platformExtensionColumnLhs = Gtk.ColumnViewColumn.new("Platform Extensions",factory_platform_extension)
                platformExtensionColumnLhs.set_resizable(True)
                platformExtensionColumnRhs = Gtk.ColumnViewColumn.new("Version",factory_platform_extension_value)
                platformExtensionColumnRhs.set_expand(True)

                platformExtensionColumnView.append_column(platformExtensionColumnLhs)
                platformExtensionColumnView.append_column(platformExtensionColumnRhs)

                PlatformExtensionDetailsScrollbar = create_scrollbar(platformExtensionColumnView)

                content_box.append(PlatformExtensionDetailsScrollbar)
                content_box.append(plat_ext_search_entry)
        elif "Device Information" in tab_name:

                deviceColumnView = Gtk.ColumnView()
                deviceColumnView.props.show_row_separators = True
                deviceColumnView.props.show_column_separators = False

                factory_devices = Gtk.SignalListItemFactory()
                factory_devices.connect("setup",setup_expander)
                factory_devices.connect("bind",bind_expander)

                factory_devices_value = Gtk.SignalListItemFactory()
                factory_devices_value.connect("setup",setup)
                factory_devices_value.connect("bind",bind1)

                deviceSelection = Gtk.SingleSelection()
                # Store already initialized at top

                deviceModel = Gtk.TreeListModel.new(DeviceDetails_Store,False,True,add_tree_node)
                deviceSelection.set_model(deviceModel)

                deviceColumnView.set_model(deviceSelection)

                deviceColumnLhs = Gtk.ColumnViewColumn.new("Device Information",factory_devices)
                deviceColumnLhs.set_resizable(True)
                deviceColumnRhs = Gtk.ColumnViewColumn.new("Details",factory_devices_value)
                deviceColumnRhs.set_expand(True)

                deviceColumnView.append_column(deviceColumnLhs)
                deviceColumnView.append_column(deviceColumnRhs)

                DeviceDetailsScrollbar = create_scrollbar(deviceColumnView)

                content_box.append(DeviceDetailsScrollbar)
        elif tab_name == "Device Extensions":
                deviceExtensionColumnView = Gtk.ColumnView()
                deviceExtensionColumnView.props.show_row_separators = True
                deviceExtensionColumnView.props.show_column_separators = False

                factory_devices_extension = Gtk.SignalListItemFactory()
                factory_devices_extension.connect("setup",setup_expander)
                factory_devices_extension.connect("bind",bind_expander)

                factory_devices_extension_value = Gtk.SignalListItemFactory()
                factory_devices_extension_value.connect("setup",setup)
                factory_devices_extension_value.connect("bind",bind1)

                deviceExtensionSelection = Gtk.SingleSelection()
                # Store already initialized at top

                search_entry = Gtk.SearchEntry()
                search_entry.set_property("placeholder-text", "Search extensions...")
                search_entry.add_css_class(css_class='toolbar')
                setMargin(search_entry, 10, 10, 10)


                def filter_func(item, data):
                    search_text = search_entry.get_text().lower()
                    if not search_text:
                        return True
                    # Check both LHS (data) and RHS (data2)
                    return search_text in item.data.lower() or search_text in item.data2.lower()

                filter_model = Gtk.FilterListModel.new(model=DeviceExtensionDetails_Store)
                custom_filter = Gtk.CustomFilter.new(filter_func, None)
                filter_model.set_filter(custom_filter)

                search_entry.connect("search-changed", lambda w: custom_filter.changed(Gtk.FilterChange.DIFFERENT))

                deviceExtensionModel = Gtk.TreeListModel.new(filter_model, False, True, add_tree_node)
                deviceExtensionSelection.set_model(deviceExtensionModel)

                deviceExtensionColumnView.set_model(deviceExtensionSelection)

                deviceExtensionColumnLhs = Gtk.ColumnViewColumn.new("Device Extensions",factory_devices_extension)
                deviceExtensionColumnLhs.set_resizable(True)
                deviceExtensionColumnRhs = Gtk.ColumnViewColumn.new("Version",factory_devices_extension_value)
                deviceExtensionColumnRhs.set_expand(True)

                deviceExtensionColumnView.append_column(deviceExtensionColumnLhs)
                deviceExtensionColumnView.append_column(deviceExtensionColumnRhs)

                DeviceExtensionDetailsScrollbar = create_scrollbar(deviceExtensionColumnView)

                content_box.append(DeviceExtensionDetailsScrollbar)
                content_box.append(search_entry)
        elif " Memory & Image\n\tInformation" in tab_name:
                deviceMemoryImageColumnView = Gtk.ColumnView()
                deviceMemoryImageColumnView.props.show_row_separators = True
                deviceMemoryImageColumnView.props.show_column_separators = False

                factory_devices_memory_image = Gtk.SignalListItemFactory()
                factory_devices_memory_image.connect("setup",setup_expander)
                factory_devices_memory_image.connect("bind",bind_expander)

                factory_devices_memory_image_value = Gtk.SignalListItemFactory()
                factory_devices_memory_image_value.connect("setup",setup)
                factory_devices_memory_image_value.connect("bind",bind1)

                deviceMemoryImageSelection = Gtk.SingleSelection()
                # Store already initialized at top

                deviceMemoryImageModel = Gtk.TreeListModel.new(DeviceMemoryImage_store,False,True,add_tree_node)
                deviceMemoryImageSelection.set_model(deviceMemoryImageModel)

                deviceMemoryImageColumnView.set_model(deviceMemoryImageSelection)

                deviceMemoryImageColumnLhs = Gtk.ColumnViewColumn.new("Device Information",factory_devices_memory_image)
                deviceMemoryImageColumnLhs.set_resizable(True)
                deviceMemoryImageColumnRhs = Gtk.ColumnViewColumn.new("Details",factory_devices_memory_image_value)
                deviceMemoryImageColumnRhs.set_expand(True)

                deviceMemoryImageColumnView.append_column(deviceMemoryImageColumnLhs)
                deviceMemoryImageColumnView.append_column(deviceMemoryImageColumnRhs)

                DeviceMemoryImageScrollbar = create_scrollbar(deviceMemoryImageColumnView)

                content_box.append(DeviceMemoryImageScrollbar)
        elif "Queue & Execution\n\tCapabilities" in tab_name:
                deviceQueueExecutionColumnView = Gtk.ColumnView()
                deviceQueueExecutionColumnView.props.show_row_separators = True
                deviceQueueExecutionColumnView.props.show_column_separators = False

                factory_devices_queue_execution = Gtk.SignalListItemFactory()
                factory_devices_queue_execution.connect("setup",setup_expander)
                factory_devices_queue_execution.connect("bind",bind_expander)

                factory_devices_queue_execution_value = Gtk.SignalListItemFactory()
                factory_devices_queue_execution_value.connect("setup",setup)
                factory_devices_queue_execution_value.connect("bind",bind1)

                deviceQueueExecutionSelection = Gtk.SingleSelection()
                # Store already initialized at top

                deviceQueueExectionModel = Gtk.TreeListModel.new(DeviceQueueExecution_store,False,True,add_tree_node)
                deviceQueueExecutionSelection.set_model(deviceQueueExectionModel)

                deviceQueueExecutionColumnView.set_model(deviceQueueExecutionSelection)

                deviceQueueExectionColumnLhs = Gtk.ColumnViewColumn.new("Device Information",factory_devices_queue_execution)
                deviceQueueExectionColumnLhs.set_resizable(True)
                deviceQueueExectionColumnRhs = Gtk.ColumnViewColumn.new("Details",factory_devices_queue_execution_value)
                deviceQueueExectionColumnRhs.set_expand(True)

                deviceQueueExecutionColumnView.append_column(deviceQueueExectionColumnLhs)
                deviceQueueExecutionColumnView.append_column(deviceQueueExectionColumnRhs)

                DeviceQueueExecutionScrollbar = create_scrollbar(deviceQueueExecutionColumnView)

                content_box.append(DeviceQueueExecutionScrollbar)
        elif "Vector Information" in tab_name:
                deviceVectorColumnView = Gtk.ColumnView()
                deviceVectorColumnView.props.show_row_separators = True
                deviceVectorColumnView.props.show_column_separators = False

                factory_devices_vector = Gtk.SignalListItemFactory()
                factory_devices_vector.connect("setup",setup_expander)
                factory_devices_vector.connect("bind",bind_expander)

                factory_devices_vector_value = Gtk.SignalListItemFactory()
                factory_devices_vector_value.connect("setup",setup)
                factory_devices_vector_value.connect("bind",bind1)

                deviceVectorSelection = Gtk.SingleSelection()
                # Store already initialized at top

                deviceVectorModel = Gtk.TreeListModel.new(DeviceVector_store,False,True,add_tree_node)
                deviceVectorSelection.set_model(deviceVectorModel)

                deviceVectorColumnView.set_model(deviceVectorSelection)

                deviceVectorColumnLhs = Gtk.ColumnViewColumn.new("Device Information",factory_devices_vector)
                deviceVectorColumnLhs.set_resizable(True)
                deviceVectorRhs = Gtk.ColumnViewColumn.new("Details",factory_devices_vector_value)
                deviceVectorRhs.set_expand(True)

                deviceVectorColumnView.append_column(deviceVectorColumnLhs)
                deviceVectorColumnView.append_column(deviceVectorRhs)

                DeviceVectorScrollbar = create_scrollbar(deviceVectorColumnView)

                content_box.append(DeviceVectorScrollbar)



    # Add the tabs to the sidebar ListBox
        content_stack.add_titled(content_box, tab_name.replace(" ", "-").lower(), tab_name)

    sidebar_scrolled_window = Gtk.ScrolledWindow.new()
    sidebar_scrolled_window.set_child(sidebar_vbox)

    def on_row_activated(listbox, row):
        for other_listbox in sidebar_listboxes:
            if other_listbox is not listbox:
                other_listbox.unselect_all()
        # Get the label from the activated row to find the tab's name
        tab_label = row.get_child()
        tab_name = tab_label.get_label()
        
        # The name for the stack child is the tab name, with spaces replaced by dashes and lowercase
        child_name = tab_name.replace(" ", "-").lower()

        # Set the visible child of the stack using its name
        content_stack.set_visible_child_name(child_name)
        
    for group_listbox in sidebar_listboxes:
        group_listbox.connect("row-activated", on_row_activated)
        group_listbox.connect("row-selected", lambda lb, row: on_row_activated(lb, row) if row else None)
    first_listbox = sidebar_listboxes[0]
    first_row = first_listbox.get_row_at_index(0)
    if first_row:
        first_listbox.select_row(first_row)
        on_row_activated(first_listbox, first_row)

    sidebar_page = Adw.NavigationPage.new(sidebar_scrolled_window, "Sidebar")
    content_page = Adw.NavigationPage.new(content_stack, "Content")
    
    # Set the sidebar and content for the split view using the new pages
    split_view.set_sidebar(sidebar_page)
    split_view.set_content(content_page)
    
    # Add the split view to its new container
    split_view_container.append(split_view)
    
    # The Platform & Device Header Bar (Option A: compact logo-left + labeled dropdowns)
    h_box = Gtk.Box.new(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    h_box.set_halign(Gtk.Align.CENTER)
    h_box.set_margin_top(16)
    h_box.set_margin_bottom(8)
    h_box.set_margin_start(12)
    h_box.set_margin_end(12)

    gpu_image = (
        get_gpuz_vendor_logo_pixbuf("")
        or GdkPixbuf.Pixbuf.new_from_file_at_size(const.APP_LOGO_PNG, 76, 76)
    )
    image_renderer = Gtk.Image()
    image_renderer.set_from_pixbuf(gpu_image)
    image_renderer.set_pixel_size(38)
    image_renderer.set_valign(Gtk.Align.END)
    h_box.append(image_renderer)

    platform_list = Gtk.StringList()
    platform_names = getPlatformNames()
    for i in platform_names:
        platform_list.append(i)

    platformLabel = Gtk.Label.new("Platform")
    platformLabel.add_css_class("caption")
    platformLabel.add_css_class("dim-label")
    platformLabel.set_halign(Gtk.Align.START)

    platform_dropdown = Gtk.DropDown()
    self.opencl_platform_dropdown = platform_dropdown
    platform_dropdown.set_model(platform_list)
    platform_dropdown.connect("notify::selected-item", selectPlatform)

    platform_box = Gtk.Box.new(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    platform_box.set_valign(Gtk.Align.CENTER)
    platform_box.append(platformLabel)
    platform_box.append(platform_dropdown)
    h_box.append(platform_box)

    AvailableDevices = Gtk.Label.new("Device")
    AvailableDevices.add_css_class("caption")
    AvailableDevices.add_css_class("dim-label")
    AvailableDevices.set_halign(Gtk.Align.START)

    Devices_list = Gtk.StringList()
    Devices_dropdown = Gtk.DropDown()
    self.opencl_devices_dropdown = Devices_dropdown
    Devices_dropdown.set_model(Devices_list)
    Devices_dropdown.connect("notify::selected-item", selectDevice)

    device_box = Gtk.Box.new(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    device_box.set_valign(Gtk.Align.CENTER)
    device_box.append(AvailableDevices)
    device_box.append(Devices_dropdown)
    h_box.append(device_box)

    if platform_names:
        platform_dropdown.set_selected(0)
    selectPlatform(platform_dropdown, 0)

    # Apply pre-selection requested from the Summary "Open" button.
    # selectPlatform above populates Devices_dropdown; we now pick the right device.
    _pending_gpu = getattr(self, '_pending_gpu_index', None)
    if _pending_gpu is not None:
        try:
            model = Devices_dropdown.get_model()
            if model and _pending_gpu < model.get_n_items():
                Devices_dropdown.set_selected(_pending_gpu)
                selectDevice(Devices_dropdown, None)
        except Exception as _e:
            print(f"OpenCL GPU pre-selection error: {_e}")
        self._pending_gpu_index = None

#    platformGrid.attach_next_to(platform_dropdown, platformLabel, Gtk.PositionType.RIGHT, 21, 1)

    numberOfPlatforms = Gtk.Label()
    setMargin(numberOfPlatforms,30,10,10)
    numberOfPlatforms.set_label("Number of Platforms :")
#    h_platform_box.append(numberOfPlatforms)
#    platformGrid.attach_next_to(numberOfPlatforms, platform_dropdown, Gtk.PositionType.RIGHT, 1, 1)

    numberOfPlatformsEntry = Gtk.Entry()
    setMargin(numberOfPlatformsEntry,30,10,10)
    numberOfPlatformsEntry.set_text(str(len(oclPlatforms)))
    numberOfPlatformsEntry.set_editable(False)
#    h_platform_box.append(numberOfPlatformsEntry)
#    platformGrid.attach_next_to(numberOfPlatformsEntry, numberOfPlatforms, Gtk.PositionType.RIGHT, 1, 1)

    numberOfDevices = Gtk.Label()
    setMargin(numberOfDevices,30,10,10)
    numberOfDevices.set_label("Number Of Devices :")
#    h_device_box.append(numberOfDevices)
#    platformGrid.attach_next_to(numberOfDevices, Devices_dropdown, Gtk.PositionType.RIGHT, 1, 1)

    tab.append(h_box)
    tab.append(split_view_container)
    return tab