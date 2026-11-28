import json
import subprocess

seccomp_profile = {
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrno": "ENOSYS",
  "architectures": [
    "SCMP_ARCH_X86_64"
  ],
  "syscalls": []
}

with open("syscalls.json", "r", encoding="utf-8") as input_file:
  syscall_input = json.load(input_file)

with open("config/seccomp/replacements.json", "r", encoding="utf-8") as replacements_file:
  replacements = json.load(replacements_file)

with open("config/seccomp/allowance.json", "r", encoding="utf-8") as allowance_file:
  allowance  = set(json.load(allowance_file))
  allowance -= set(replacements)

allowed_names = []
syscalls      = seccomp_profile["syscalls"]

for (name, return_number) in syscall_input.items():
  if return_number == 0:
    if name in replacements:
      for rule in replacements[name]:
        syscalls.append({
          "names": [name],
          "action": "SCMP_ACT_ALLOW",
          "args": rule["args"]
        })
    # make it visible when something was used but not allowed
    elif name not in allowance:
      syscalls.append({
        "names": [name],
        "action": "SCMP_ACT_ERRNO",
        "errnoRet": 1
      })
    else:
      allowed_names.append(name)
  else:
    syscalls.append({
      "names": [name],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": int(return_number)
    })

if allowed_names:
  allowed_names.sort()

  syscalls.append({
    "names": allowed_names,
    "action": "SCMP_ACT_ALLOW",
  })

with open("seccomp-profile.json", "w", encoding="utf-8") as output_file:
  json.dump(seccomp_profile, output_file, separators=(",", ":"))
