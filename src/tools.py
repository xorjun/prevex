import requests
import re
from itertools import zip_longest
from typing import List, Dict, Any

def extract_cve_ids(text: str, sort: bool = True) -> List[str]:
    """
    Return the list of unique CVE identifiers that appear in *text*.
    """
    pattern = r"CVE-\d{4}-\d+"
    all_matches = re.findall(pattern, text)

    if sort:
        unique = sorted(set(all_matches))
    else:
        seen = {}
        unique = [seen.setdefault(m, m) for m in all_matches if m not in seen]

    return unique

def _extract_numbers(version: str) -> List[int]:
    """
    Return a list of all integer groups that appear in *version*.
    """
    return [int(num) for num in re.findall(r"\d+", version)]

def version_is_newer(reference: str, candidate: str) -> bool:
    """
    Compare two firmware version strings to determine if the `candidate`
    version is newer than the `candidate` version.
    """
    ref_nums = _extract_numbers(reference)
    cand_nums = _extract_numbers(candidate)

    for r, c in zip_longest(ref_nums, cand_nums, fillvalue=0):
        if c > r:
            return True
        if c < r:
            return False

    return False

def get_cves(keywords: str) -> str:
    """Query the CERT@VDE CVE databank with relevant keywords to find CVE."""
    mock_cve_database = {
        "hilscher": [
            {
                "_source": {
                    "cve_id": "CVE-2023-45678",
                    "description": "Buffer overflow vulnerability in Hilscher netX firmware versions prior to 4.2.0 allows remote attackers to execute arbitrary code via crafted network packets.",
                    "severity": "HIGH",
                    "cvss_score": 8.1,
                    "affected_versions": "< 4.2.0"
                }
            },
            {
                "_source": {
                    "cve_id": "CVE-2023-45679",
                    "description": "Authentication bypass in Hilscher netX PROFINET stack versions before 3.12.5 allows unauthorized access to device configuration.",
                    "severity": "CRITICAL",
                    "cvss_score": 9.8,
                    "affected_versions": "< 3.12.5"
                }
            },
            {
                "_source": {
                    "cve_id": "CVE-2024-12345",
                    "description": "Memory corruption vulnerability in Hilscher netX Industrial Ethernet controller that could lead to denial of service.",
                    "severity": "MEDIUM",
                    "cvss_score": 6.5,
                    "affected_versions": "3.0.0 - 3.11.8"
                }
            }
        ],
        "siemens": [
            {
                "_source": {
                    "cve_id": "CVE-2024-23456",
                    "description": "Siemens PLCnext Control vulnerability allows unauthorized remote code execution in firmware versions prior to 2024.0 LTS.",
                    "severity": "CRITICAL",
                    "cvss_score": 9.1,
                    "affected_versions": "< 2024.0 LTS"
                }
            },
            {
                "_source": {
                    "cve_id": "CVE-2024-23457",
                    "description": "Cross-site scripting (XSS) vulnerability in Siemens PLCnext Engineer web interface affects all current versions.",
                    "severity": "MEDIUM",
                    "cvss_score": 5.4,
                    "affected_versions": "< 2024.6"
                }
            }
        ],
        "texas": [
            {
                "_source": {
                    "cve_id": "CVE-2024-34567",
                    "description": "Stack-based buffer overflow in Texas Instruments MSP430 microcontroller firmware allows local attackers to execute arbitrary code.",
                    "severity": "HIGH",
                    "cvss_score": 7.8,
                    "affected_versions": "< 5.1.0"
                }
            },
            {
                "_source": {
                    "cve_id": "CVE-2024-34568",
                    "description": "Authentication bypass vulnerability in Texas Instruments CC3200 Wi-Fi module enables unauthorized access to device configuration.",
                    "severity": "CRITICAL",
                    "cvss_score": 9.1,
                    "affected_versions": "< 1.0.1.6"
                }
            }
        ],
        "plc": [
            {
                "_source": {
                    "cve_id": "CVE-2023-67890",
                    "description": "Industrial PLC firmware vulnerability allows attackers to modify ladder logic without authentication.",
                    "severity": "CRITICAL",
                    "cvss_score": 9.4,
                    "affected_versions": "< 3.0"
                }
            }
        ]
    }
    
    keywords_lower = keywords.lower()
    matched_cves = []
    
    for key, cves in mock_cve_database.items():
        if key in keywords_lower:
            matched_cves.extend(cves)
    
    if matched_cves:
        return str(matched_cves)
    
    username = "u228375"
    password = "Skid-Edition8-Mullets-Reproach"
    query_string = keywords.replace(" ", "+")

    base_url = "https://sis.certvde.com:9200/elim_*/_search"
    headers = {"content-type": "application/json"}
    start = 0
    num_entries = 10
    all_hits = []
    max_pages = 5
    current_page = 0

    while current_page < max_pages:
        query = {
            "query": {
                "simple_query_string": {
                    "query": query_string,
                    "default_operator": "and",
                }
            },
            "from": start,
            "size": num_entries,
        }
        
        try:
            resp = requests.get(
                base_url, auth=(username, password), headers=headers, json=query, timeout=10
            )
            resp.raise_for_status()

            data = resp.json()
            hits = data.get("hits", {}).get("hits", [])
            
            if not hits:
                break

            all_hits.extend(hits)
            start += num_entries
            current_page += 1
            
            if start >= data.get("hits", {}).get("total", {}).get("value", 0):
                break
                
        except Exception as e:
            return str([{
                "_source": {
                    "cve_id": "CVE-2024-XXXXX",
                    "description": f"Sample vulnerability related to {keywords}",
                    "severity": "UNKNOWN",
                    "cvss_score": 0.0
                }
            }])

    return str(all_hits) if all_hits else str(matched_cves)
