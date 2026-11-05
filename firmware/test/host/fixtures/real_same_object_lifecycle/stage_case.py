"""Stage the existing Product packages and production System startup document."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

product, inputs, case = map(Path, sys.argv[1:])
fixtures = Path(__file__).resolve().parent.parent
subprocess.run([sys.executable, str(fixtures / "real_product_assembly_failure/prepare_case.py"),
                str(product), str(inputs), str(case)], check=True)
helper = product / "firmware/components/shell_circular/tools/stage_startup.cmake"
source = product / "firmware/components/shell_circular/resources/startup.json"
# Use the same helper as the production Shell CMake. The script is retained in
# the private case as evidence, outside the runtime's apps/system storage trees.
script = case / "stage-system.cmake"
script.write_text(f'include("{helper}")\nespocket_stage_circular_startup("{case / "system"}")\n')
subprocess.run(["cmake", "-P", str(script)], check=True)
assert (case / "system/circular/startup.json").read_bytes() == source.read_bytes()
inventory = {path.relative_to(case).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
             for root in (case / "apps", case / "system")
             for path in sorted(root.rglob("*")) if path.is_file()}
(case / "staged-inputs.json").write_text(json.dumps(inventory, indent=2) + "\n")
(case / "system-staging.json").write_text(json.dumps({
    "helper": str(helper), "helper_sha256": hashlib.sha256(helper.read_bytes()).hexdigest(),
    "source": str(source), "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "output": "system/circular/startup.json", "method": "unchanged production CMake helper",
}, indent=2) + "\n")
print(f"Current Product packages and System resources staged: {len(inventory)} files.")
