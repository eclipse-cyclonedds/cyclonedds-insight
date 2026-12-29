"""
 * Copyright(c) 2024 Sven Trittler
 *
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v. 2.0 which is available at
 * http://www.eclipse.org/legal/epl-2.0, or the Eclipse Distribution License
 * v. 1.0 which is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: EPL-2.0 OR BSD-3-Clause
"""

from typing import Optional, List
from cyclonedds.builtin import DcpsParticipant
from cyclonedds import core, dynamic
from cyclonedds import core
from cyclonedds.core import Policy
from cyclonedds.util import duration
from dds_access.domain_participant_factory import DomainParticipantFactory
from loguru import logger as logging
import xml.etree.ElementTree as ET
import os
import re
from pathlib import Path


HOSTNAMES     = ["__Hostname",    "dds.sys_info.hostname", "fastdds.physical_data.host"]
PROCESS_NAMES = ["__ProcessName", "dds.sys_info.executable_filepath", "fastdds.application.id"]
PIDS          = ["__Pid",         "dds.sys_info.process_id", "fastdds.physical_data.process"]
ADDRESSES     = ["__NetworkAddresses"]
DEBUG_MONITORS = ["__DebugMonitor"]

CYCLONEDDS_URI_NAME = "CYCLONEDDS_URI"

MAX_SAMPLE_SIZE = 67108863

VENDOR_ID_MAP = {
    (0x01, 0x01): {"name": "RTI Connext DDS", "short_name": "RTI", "picture": ""},
    (0x01, 0x02): {"name": "OpenSplice DDS", "short_name": "OSPL", "picture": "qrc:/res/images/vortex-ospl.png"},
    (0x01, 0x03): {"name": "OpenDDS", "short_name": "OpenDDS", "picture": ""},
    (0x01, 0x04): {"name": "Mil-DDS", "short_name": "MilDDS", "picture": ""},
    (0x01, 0x05): {"name": "InterCOM DDS", "short_name": "InterCOM", "picture": ""},
    (0x01, 0x06): {"name": "CoreDX DDS", "short_name": "CoreDX", "picture": ""},
    (0x01, 0x07): {"name": "Lakota Technical Solutions (Not Active)", "short_name": "Lakota", "picture": ""},
    (0x01, 0x08): {"name": "ICOUP Consulting (Not Active)", "short_name": "ICOUP", "picture": ""},
    (0x01, 0x09): {"name": "Diamond DDS", "short_name": "Diamond", "picture": ""},
    (0x01, 0x0A): {"name": "RTI Connext DDS Micro", "short_name": "RTI Micro", "picture": ""},
    (0x01, 0x0B): {"name": "Vortex Cafe", "short_name": "Vortex Cafe", "picture": ""},
    (0x01, 0x0C): {"name": "PrismTech (Not Active)", "short_name": "PrismTech", "picture": ""},
    (0x01, 0x0D): {"name": "Vortex Lite", "short_name": "Vortex Lite", "picture": ""},
    (0x01, 0x0E): {"name": "Qeo (Not Active)", "short_name": "Qeo", "picture": ""},
    (0x01, 0x0F): {"name": "FastRTPS / FastDDS", "short_name": "FastDDS", "picture": ""},
    (0x01, 0x10): {"name": "Eclipse Cyclone DDS", "short_name": "Cyclone", "picture": "qrc:/res/images/cyclonedds.png"},
    (0x01, 0x11): {"name": "GurumDDS", "short_name": "Gurum", "picture": ""},
    (0x01, 0x12): {"name": "RustDDS", "short_name": "RustDDS", "picture": ""},
    (0x01, 0x13): {"name": "ZRDDS", "short_name": "ZRDDS", "picture": ""},
    (0x01, 0x14): {"name": "Dust DDS", "short_name": "Dust", "picture": ""},
    (0x01, 0x15): {"name": "Safe DDS (eProsima)", "short_name": "SafeDDS", "picture": ""},
    (0x01, 0x16): {"name": "Federated Designs DDS Tools", "short_name": "FDDS", "picture": ""},
    (0x01, 0x17): {"name": "Rocket Edge Connect for DDS", "short_name": "Rocket", "picture": ""},
    (0x01, 0x18): {"name": "Bell Digital Backbone RTPS", "short_name": "Bell RTPS", "picture": ""},
    (0x01, 0x19): {"name": "int2DDS", "short_name": "int2DDS", "picture": ""},
    (0x01, 0x1A): {"name": "HDDS (High Performance DDS)", "short_name": "HDDS", "picture": ""},
    (0x01, 0x1B): {"name": "Zenzen DDS", "short_name": "Zenzen", "picture": ""},
    (0x01, 0x1C): {"name": "SmartDDS", "short_name": "SmartDDS", "picture": ""},
    # Not on the OMG list: ZeroDDS uses 0x01F0 until the OMG assigns it an ID.
    (0x01, 0xF0): {"name": "ZeroDDS", "short_name": "ZeroDDS", "picture": ""},
}

UNKNOWN_VENDOR_INFO = {"name": "Unknown", "short_name": "DDS", "picture": ""}

def getProperty(p: Optional[DcpsParticipant], names: List[str]):
    propName: str = "Unknown"
    if p is None:
        return propName
    for item in names:
        if p.qos[core.Policy.Property(item, "Unknown")] is not None:
            propName = str(p.qos[core.Policy.Property(item, "Unknown")].value)
            if propName != "Unknown":
                break
    return propName

def formatProcessName(name: str) -> str:
    # Strip directories while preserving the full executable or application ID.
    return Path(name.replace("\\", os.path.sep)).name

def getProcessName(p: Optional[DcpsParticipant]) -> str:
    return formatProcessName(getProperty(p, PROCESS_NAMES))

def getAppName(p: Optional[DcpsParticipant]):
    return getProcessName(p) + ":" + getProperty(p, PIDS)

def looksLikeHostname(s: str) -> bool:
    if not s or len(s) > 255:
        return False
    if " " in s or "<" in s or ">" in s:
        return False
    return True

def isLikelyOpensplice(participant: DcpsParticipant) -> bool:
    if participant is None:
        return False
    guid_bytes = participant.key.bytes
    vendor_tuple = (guid_bytes[0], guid_bytes[1])
    if vendor_tuple == (0x01, 0x02) or vendor_tuple not in VENDOR_ID_MAP:
        return True
    return False

def getVendorInfo(p: Optional[DcpsParticipant]) -> dict:
    if p is None:
        return UNKNOWN_VENDOR_INFO
    guid_bytes = p.key.bytes
    vendor_tuple = (guid_bytes[0], guid_bytes[1])
    vendorInfo = VENDOR_ID_MAP.get(vendor_tuple)
    if vendorInfo is None and isLikelyOpensplice(p):
        vendorInfo = VENDOR_ID_MAP[(0x01, 0x02)]
    return vendorInfo or UNKNOWN_VENDOR_INFO

def getVendorName(p: Optional[DcpsParticipant]) -> str:
    return getVendorInfo(p).get("name", "Unknown")

def getVendorShortName(p: Optional[DcpsParticipant]) -> str:
    return getVendorInfo(p).get("short_name", "DDS")

def getVendorPicture(p: Optional[DcpsParticipant]) -> str:
    return getVendorInfo(p).get("picture", "")

def getHostname(p: Optional[DcpsParticipant]):
    hostnameRaw = getProperty(p, HOSTNAMES)
    if ":" in hostnameRaw:
        hostnameSplit = hostnameRaw.split(":")
        if len(hostnameSplit) > 0:
            return hostnameSplit[0]

    if hostnameRaw == "Unknown":
        if p is not None and isLikelyOpensplice(p):
            userdata_policy = p.qos[Policy.Userdata(data=b"")]
            if userdata_policy and userdata_policy.data:
                try:
                    userdata_str = userdata_policy.data.decode("utf-8").strip()
                    if looksLikeHostname(userdata_str):
                        return userdata_str
                except Exception as e:
                    logging.error(f"Failed to decode Userdata for hostname: {str(e)}")

    return hostnameRaw


def isVendorCycloneDDS(p: Optional[DcpsParticipant]) -> bool:

    if p is not None:
        try:
            cyc_prop_host = p.qos[core.Policy.Property(HOSTNAMES[0], "Unknown")]
            cyc_prop_proc = p.qos[core.Policy.Property(PROCESS_NAMES[0], "Unknown")]
            cyc_prop_pid = p.qos[core.Policy.Property(PIDS[0], "Unknown")]
            if None in [cyc_prop_host, cyc_prop_proc, cyc_prop_pid]:
                return False
            else:
                return True
        except Exception:
            pass

    return False

def getConfiguredDomainIds():

    def expandEnvVariable(value):
        pattern = re.compile(r'\${(\w+)}|\$(\w+)')
        def replacer(match):
            var_name = match.group(1) or match.group(2)
            return os.getenv(var_name, "0")
        return pattern.sub(replacer, value)

    cycloneUriContent = os.getenv(CYCLONEDDS_URI_NAME)
    if not cycloneUriContent:
        # variable not set (None or empty str)
        return []

    if cycloneUriContent.startswith("file://"):
        cycloneUriContent = cycloneUriContent.replace("file://", "")

    try:
        if os.path.isabs(cycloneUriContent) or os.path.exists(cycloneUriContent):
            with open(cycloneUriContent, 'r') as file:
                content = file.read()
            root = ET.fromstring(content)
        else:
            root = ET.fromstring(cycloneUriContent)
    except Exception as e:
        logging.error(f"Failed to parse {CYCLONEDDS_URI_NAME} xml: {str(e)}")
        return []

    domain_ids = set()
    for domain in root.findall("./{*}Domain"):
        domain_id_str = domain.get("Id", "any")
        if domain_id_str.lower() == "any":
            continue
        else:
            try:
                domain_id_str = expandEnvVariable(domain_id_str)
                domain_id = int(domain_id_str)
                domain_ids.add(domain_id)
            except Exception as e:
                logging.error(f"Failed to get domain id: {str(e)} from {domain_id_str}")

    return sorted(domain_ids)


def getDataType(domainId, endp):
    with DomainParticipantFactory.get_participant(domainId) as participant:
        try:
            requestedDataType, _ = dynamic.get_types_for_typeid(participant, endp.type_id, duration(seconds=3))
            return requestedDataType
        except Exception as e:
            logging.error(str(e))

    return None

def normalizeGuid(guid: str) -> str:

    parts = guid.split(':')
    if len(parts) != 4:
        return guid

    part0 = parts[0].rjust(8, '0')
    part1 = parts[1].rjust(8, '0')
    part2 = parts[2].rjust(8, '0')
    part3 = parts[3].zfill(8)

    return f"{part0}-{part1[:4]}-{part1[4:8]}-{part2[:4]}-{part2[4:8]}{part3}"
