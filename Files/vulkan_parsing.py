import re


_GPU_HEADER = re.compile(r"^\s*GPU\s*(\d+)\s*:")


def gpu_block_lines(content, gpu_index):
    """Return one GPU block without its heading."""
    lines = content.splitlines(keepends=True)
    start = None
    end = len(lines)
    for index, line in enumerate(lines):
        match = _GPU_HEADER.match(line)
        if not match:
            continue
        if start is None:
            if int(match.group(1)) == gpu_index:
                start = index + 1
        else:
            end = index
            break
    return lines[start:end] if start is not None else []


def section_lines(lines, start_marker, stop_markers=(), include_start=False):
    """Extract non-empty lines between marker strings."""
    result = []
    active = False
    for line in lines:
        if not active:
            if start_marker in line:
                active = True
                if include_start and line.strip():
                    result.append(line)
            continue
        if any(marker in line for marker in stop_markers):
            break
        if line.strip():
            result.append(line)
    return result


def parse_vulkan_summary_device(content, gpu_index):
    lines = gpu_block_lines(content, gpu_index)
    cleaned = []
    for line in lines:
        if not line.strip():
            continue
        newline = "\n" if line.endswith("\n") else ""
        cleaned.append(re.sub(r"\([0-9].*", "", line.rstrip("\n")) + newline)
    return sorted(cleaned)


def parse_pipeline_lines(content, gpu_index):
    lines = []
    for line in gpu_block_lines(content, gpu_index):
        if "VkPhysicalDeviceLimits:" in line:
            break
        if "pipeline" in line:
            lines.append(line)
    return lines


def parse_lscpu_device_info(content):
    lines = content.splitlines(keepends=True)
    cpu_info = sorted(
        (line for line in lines if "name" in line or line.startswith(("CPU", "L"))),
        reverse=True,
    )
    cpu_core_info = sorted(line for line in lines if " per " in line)
    return cpu_info, cpu_core_info


def parse_meminfo_lines(content):
    return [line for line in content.splitlines(keepends=True) if "Mem" in line]


def split_device_info_lines(lines):
    lhs = []
    rhs = []
    for line in lines:
        if line.strip():
            lhs.append(re.sub(r"[=,:].*", "", line))
        value = re.search(r"[=,:].*", line)
        if value:
            newline = "\n" if line.endswith("\n") else ""
            rhs.append(value.group(0) + newline)
    return lhs, rhs


def extract_format_feature_lines(lines, format_name, feature_group):
    format_name = format_name.strip()
    format_header = (
        format_name if format_name.startswith("FORMAT_") else f"FORMAT_{format_name}"
    )
    format_section = []
    active = False
    for line in lines:
        if not active:
            if line.strip() == format_header:
                active = True
                format_section.append(line)
            continue
        format_section.append(line)
        if "Common" in line:
            break

    start_marker, stop_marker = {
        "linear": ("linear", "optimal"),
        "optimal": ("optimal", "buffer"),
        "buffer": ("buffer", "Common"),
    }[feature_group]
    result = []
    active = False
    for line in format_section:
        if not active:
            if start_marker in line:
                active = True
            continue
        if stop_marker in line:
            break
        result.append(line)
    return result


def extract_device_properties(content, gpu_index):
    block = gpu_block_lines(content, gpu_index)
    return section_lines(
        block,
        "VkPhysicalDeviceSparseProperties:",
        ("Device Extensions",),
        include_start=True,
    )


def extract_device_extensions(content, gpu_index):
    block = gpu_block_lines(content, gpu_index)
    extensions = section_lines(
        block, "Device Extensions", ("VkQueueFamilyProperties",)
    )
    return sorted(line for line in extensions if "VK_" in line)


def extract_device_formats(content, gpu_index):
    device_formats = section_lines(
        gpu_block_lines(content, gpu_index),
        "Format Properties:",
        ("Unsupported Formats:", "Presentable Surfaces:"),
    )
    if device_formats:
        return device_formats
    return section_lines(
        content.splitlines(keepends=True),
        "Format Properties:",
        ("Unsupported Formats:", "Presentable Surfaces:"),
    )


def extract_memory_types(content, gpu_index):
    return section_lines(
        gpu_block_lines(content, gpu_index),
        "memoryTypes:",
        ("VkPhysicalDeviceFeatures:",),
    )


def extract_memory_heaps(content, gpu_index):
    return section_lines(
        gpu_block_lines(content, gpu_index),
        "memoryHeaps:",
        ("memoryTypes:", "VkPhysicalDeviceFeatures:"),
    )


def extract_queue_properties(content, gpu_index):
    block = gpu_block_lines(content, gpu_index)
    for index, line in enumerate(block):
        if "VkPhysicalDeviceMemoryProperties:" in line:
            block = block[:index]
            break
    return section_lines(
        block,
        "VkQueueFamilyProperties:",
    )


def extract_instance_extensions(content):
    return sorted(
        line for line in section_lines(content.splitlines(keepends=True),
                                       "Instance Extensions", ("Layers:",))
        if "VK_" in line
    )


def extract_instance_layers(content):
    return section_lines(
        content.splitlines(keepends=True),
        "Layers:",
        ("Presentable Surfaces:",),
    )


def extract_device_surface(content, gpu_index):
    surface_lines = section_lines(
        content.splitlines(keepends=True),
        "Presentable Surfaces:",
        ("Device Properties and Extensions",),
    )
    gpu_marker = re.compile(r"^\s*GPU\s+id\s*:\s*(\d+)\b")
    result = []
    active = False
    for line in surface_lines:
        match = gpu_marker.match(line)
        if match:
            if active:
                break
            active = int(match.group(1)) == gpu_index
            continue
        if not active:
            continue
        if "Groups:" in line:
            break
        if line.strip():
            result.append(line)
    return result


def extract_device_limits(content, gpu_index):
    block = gpu_block_lines(content, gpu_index)
    limits = section_lines(
        block,
        "VkPhysicalDeviceLimits:",
        ("VkPhysicalDeviceSparseProperties:",),
    )
    for index, line in enumerate(limits):
        if "--" in line:
            return [item for item in limits[index + 1:] if item.strip()]
    return []


def extract_vulkan_header_subtitle(content, gpu_index):
    """Return a concise 'Device Type • Vulkan X.Y.Z • driver version • driverInfo' subtitle."""
    device_type_map = {
        "PHYSICAL_DEVICE_TYPE_DISCRETE_GPU": "Discrete GPU",
        "PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU": "Integrated GPU",
        "PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU": "Virtual GPU",
        "PHYSICAL_DEVICE_TYPE_CPU": "CPU",
        "PHYSICAL_DEVICE_TYPE_OTHER": "Other",
    }
    fields = {}
    for line in gpu_block_lines(content, gpu_index):
        stripped = line.strip()
        if "=" not in stripped:
            continue
        key, val = (part.strip() for part in stripped.split("=", 1))
        if key in ("apiVersion", "driverVersion", "deviceType", "driverName", "driverInfo") and key not in fields:
            fields[key] = val
            if len(fields) == 5:
                break

    parts = []
    if "deviceType" in fields:
        raw_type = fields["deviceType"]
        parts.append(
            device_type_map.get(
                raw_type,
                raw_type.replace("PHYSICAL_DEVICE_TYPE_", "").replace("_", " ").title(),
            )
        )
    if "apiVersion" in fields:
        api_ver = re.sub(r"\s*\([^)]*\)\s*$", "", fields["apiVersion"]).strip()
        if api_ver:
            parts.append(f"Vulkan {api_ver}")

    driver_name = fields.get("driverName", "").strip()
    driver_ver = re.sub(r"\s*\([^)]*\)\s*$", "", fields.get("driverVersion", "")).strip()
    driver_str = " ".join(tok for tok in (driver_name, driver_ver) if tok)
    if driver_str:
        parts.append(driver_str)

    driver_info = fields.get("driverInfo", "").strip()
    if driver_info and driver_info != driver_name:
        parts.append(driver_info)

    return "  •  ".join(parts)


def _indent_level(line):
    """Return expanded indentation depth (tabs counted as 4 spaces) for vulkaninfo lines."""
    expanded = line.expandtabs(4)
    return len(expanded) - len(expanded.lstrip(" "))


def _clean_size_token(raw_value, size_formatter=None):
    """Normalize a vulkaninfo heap size/budget/usage value."""
    match = re.match(r"^\s*(\d+(?:\.\d+)?)", raw_value)
    if size_formatter is not None and match:
        return size_formatter(match.group(1))
    return raw_value.strip()


def parse_memory_heaps_and_types(content, gpu_index, size_formatter=None):
    """Parse memoryHeaps and memoryTypes for a GPU and group types under their heapIndex."""
    heaps = []
    heap_by_index = {}
    current_heap = None
    in_heap_flags = False

    for line in extract_memory_heaps(content, gpu_index):
        stripped = line.strip()
        if not stripped:
            continue
        heap_match = re.match(r"^memoryHeaps\[(\d+)\]\s*:$", stripped)
        if heap_match:
            idx = int(heap_match.group(1))
            current_heap = {
                "index": idx,
                "label": f"memoryHeaps[{idx}]",
                "size": "",
                "properties": [],
                "flags": [],
                "types": [],
            }
            heaps.append(current_heap)
            heap_by_index[idx] = current_heap
            in_heap_flags = False
            continue

        if current_heap is None:
            continue

        if stripped.startswith("flags:"):
            in_heap_flags = True
            continue

        if "=" in stripped and not stripped.startswith("MEMORY_HEAP_"):
            in_heap_flags = False
            key, val = (part.strip() for part in stripped.split("=", 1))
            if key in ("size", "budget", "usage"):
                formatted = _clean_size_token(val, size_formatter)
                if key == "size":
                    current_heap["size"] = formatted
                current_heap["properties"].append((key, formatted))
            continue

        if in_heap_flags:
            current_heap["flags"].append(stripped)

    types = []
    current_type = None
    sub_stack = []

    for line in extract_memory_types(content, gpu_index):
        stripped = line.strip()
        if not stripped:
            continue
        type_match = re.match(r"^memoryTypes\[(\d+)\]\s*:$", stripped)
        if type_match:
            idx = int(type_match.group(1))
            current_type = {
                "index": idx,
                "label": f"memoryTypes[{idx}]",
                "heap_index": None,
                "property_flags": [],
                "subsections": [],
            }
            types.append(current_type)
            sub_stack = []
            continue

        if current_type is None:
            continue

        indent = _indent_level(line)
        if stripped.startswith("heapIndex"):
            _, val = stripped.split("=", 1)
            try:
                current_type["heap_index"] = int(val.strip())
            except ValueError:
                current_type["heap_index"] = None
            sub_stack = []
            continue

        if stripped.startswith("propertyFlags"):
            sub_stack = [("propertyFlags", indent)]
            continue

        if sub_stack and sub_stack[0][0] == "propertyFlags" and indent > sub_stack[0][1]:
            flag = stripped.replace("MEMORY_PROPERTY_", "")
            current_type["property_flags"].append(flag)
            continue

        if sub_stack and sub_stack[0][0] == "propertyFlags" and indent <= sub_stack[0][1]:
            sub_stack = []

        label = stripped.rstrip(":") if stripped.endswith(":") else stripped
        label = label.replace("FORMAT_", "")
        node = {"label": label, "children": []}
        while sub_stack and sub_stack[-1][1] >= indent:
            sub_stack.pop()
        if sub_stack:
            sub_stack[-1][0]["children"].append(node)
        else:
            current_type["subsections"].append(node)
        sub_stack.append((node, indent))

    unassigned = []
    for mtype in types:
        h_idx = mtype["heap_index"]
        if h_idx in heap_by_index:
            heap_by_index[h_idx]["types"].append(mtype)
        else:
            unassigned.append(mtype)

    return heaps, types, unassigned
