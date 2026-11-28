import re

from errors import SchemaError

class Schema:
  def __init__(self, type_=object, required=False):
    self.type_    = type_
    self.required = required

  def validate(self, name, data):
    if not isinstance(data, self.type_):
      raise SchemaError(f"{name} is not type {self.type_.__name__}")

class IntSchema(Schema):
  def __init__(self, min_=None, **kwargs):
    super().__init__(type_=int, **kwargs)

    self.min_ = min_

  def validate(self, name, data):
    super().validate(name, data)

    if self.min_ is not None and data < self.min_:
      raise SchemaError(f"{name} < {self.min_}")

class StringSchema(Schema):
  def __init__(self, pattern=None, **kwargs):
    super().__init__(type_=str, **kwargs)

    self.pattern = pattern

  def validate(self, name, data):
    super().validate(name, data)

    if self.pattern is not None and not re.fullmatch(self.pattern, data):
      raise SchemaError(f"{name} does not match {self.pattern}")

class DictSchema(Schema):
  def __init__(self, items=None, strict=True, **kwargs):
    super().__init__(type_=dict, **kwargs)

    self.items  = items if items is not None else {}
    self.strict = strict

  def validate(self, name, data):
    super().validate(name, data)

    for (key, schema_) in self.items.items():
      if schema_.required and key not in data:
        raise SchemaError(f"{name}.{key} is missing")

    for (key, value) in data.items():
      if key not in self.items:
        if self.strict:
          raise SchemaError(f"{name}.{key} is an unknown key")

        continue

      self.items[key].validate(f"{name}.{key}", value)

class ListSchema(Schema):
  def __init__(self, entry_schema=None, min_size=None, max_size=None, **kwargs):
    super().__init__(type_=list, **kwargs)

    self.entry_schema = entry_schema
    self.min_size     = min_size
    self.max_size     = max_size

  def validate(self, name, data):
    super().validate(name, data)

    data_size = len(data)

    if self.min_size is not None and data_size < self.min_size:
      raise SchemaError(f"{name} has less than {self.min_size} entries")

    if self.max_size is not None and data_size > self.max_size:
      raise SchemaError(f"{name} has more than {self.max_size} entries")

    if self.entry_schema:
      for (i, entry) in enumerate(data):
        self.entry_schema.validate(f"{name}[{i}]", entry)

class AnyOfSchema(Schema):
  def __init__(self, schemas=None, **kwargs):
    super().__init__(type_=object, **kwargs)

    self.schemas = schemas

  def validate(self, name, data):
    super().validate(name, data)

    if not self.schemas:
      raise SchemaError(f"{name} has no schemas to match against")

    errors = set()

    for schema_ in self.schemas:
      try:
        schema_.validate(name, data)
        return
      except SchemaError as e:
        errors.add(str(e))

    raise SchemaError(f"{name} failed to match any of the allowed schemas: {', '.join(errors)}")

__ONE_OR_MORE_VISIBLE = r"[!-~]+"
__ABSOLUTE_PATH       = r"/[^\u0000]*"
__RELATIVE_PATH       = r"[^/][^\u0000]*"
__ENV                 = r"[^\u0000=]+=[^\u0000]*"
__ERRNO               = r"SCMP_ACT_ERRNO"
__ALLOW               = r"SCMP_ACT_ALLOW"
# from https://github.com/opencontainers/image-spec/blob/13cff54902ec9ad6320cbc487a685b66fcd67171/descriptor.md#digests
__MANIFEST_DIGEST     = r"[a-z0-9]+([+._-][a-z0-9]+)*:[a-zA-Z0-9=_-]+"
# from https://github.com/seccomp/libseccomp/blob/de2bf463afa565e1573f58096167e31eaf6e08b6/include/seccomp.h.in#L88
__SCMP_CMP_OP         = r"SCMP_CMP_(NE|LT|LE|EQ|GE|GT|MASKED_EQ)"
# from https://github.com/opencontainers/distribution-spec/issues/52#issuecomment-459456439
__IMAGE_TAG           = r"[a-zA-Z0-9_][a-zA-Z0-9._-]{0,127}"

__DEVICE_PATH    = rf"/dev{__ABSOLUTE_PATH}"

_NON_NEGATIVE_INT     = IntSchema(min_=0)
_NON_NEGATIVE_INT_REQ = IntSchema(min_=0, required=True)

_ABSOLUTE_PATH   = StringSchema(pattern=__ABSOLUTE_PATH)
_VISIBLE         = StringSchema(pattern=__ONE_OR_MORE_VISIBLE)
_VISIBLE_REQ     = StringSchema(pattern=__ONE_OR_MORE_VISIBLE, required=True)

_SYSCALL_ARGS_ENTRY = DictSchema(items={
  "op": StringSchema(pattern=__SCMP_CMP_OP, required=True),
  "index": _NON_NEGATIVE_INT_REQ,
  "value": _NON_NEGATIVE_INT_REQ,
  "valueTwo": _NON_NEGATIVE_INT
})

_RELATIVE_PATH_LIST = ListSchema(entry_schema=StringSchema(pattern=__RELATIVE_PATH))

SETTINGS = DictSchema(items={
  "network": Schema(type_=bool),
  "reference": Schema(type_=bool),
  "uid": _NON_NEGATIVE_INT,
  "pids-limit": _NON_NEGATIVE_INT,
  "cpu-period": _NON_NEGATIVE_INT,
  "cpu-quota": _NON_NEGATIVE_INT,
  "memory-high": _NON_NEGATIVE_INT,
  "memory-max": _NON_NEGATIVE_INT,
  "device-iops": _NON_NEGATIVE_INT,
  "device-bps": _NON_NEGATIVE_INT,
  "nofile": _NON_NEGATIVE_INT,
  "locks": _NON_NEGATIVE_INT,
  "sigpending": _NON_NEGATIVE_INT,
  "tag": StringSchema(pattern=__IMAGE_TAG),
  "certificate-identity": _VISIBLE,
  "certificate-oidc-issuer": _VISIBLE,
  "registry": _VISIBLE,
  "sandbox-path": _ABSOLUTE_PATH,
  "disk-name": StringSchema(pattern=__DEVICE_PATH),
  "mount-parent": _ABSOLUTE_PATH,
  "working-dir": _ABSOLUTE_PATH,
  "volumes": DictSchema(items={
    "rw": _RELATIVE_PATH_LIST,
    "ro": _RELATIVE_PATH_LIST,
    "tmpfs": _RELATIVE_PATH_LIST
  }),
  "env": ListSchema(entry_schema=StringSchema(pattern=__ENV))
})

VERIFY_OUTPUT = ListSchema(entry_schema=DictSchema(items={
  "critical": DictSchema(required=True, strict=False, items={
    "type": _VISIBLE_REQ,
    "image": DictSchema(required=True, items={
      "docker-manifest-digest": StringSchema(pattern=__MANIFEST_DIGEST, required=True)
    })
  }),
  "optional": DictSchema()
}))

ATTEST_OUTPUT = DictSchema(items={
  "payload": _VISIBLE_REQ,
  "payloadType": _VISIBLE,
  "signatures": ListSchema()
})

ATTEST_PAYLOAD = DictSchema(items={
  "_type": _VISIBLE,
  "predicateType": _VISIBLE,
  "predicate": DictSchema(required=True, items={
    "defaultAction": StringSchema(pattern=__ERRNO, required=True),
    "defaultErrno": _VISIBLE_REQ,
    "architectures": ListSchema(required=True),
    "syscalls": ListSchema(required=True, entry_schema=AnyOfSchema(schemas=[
      DictSchema(items={
        "errnoRet": _NON_NEGATIVE_INT_REQ,
        "action": StringSchema(pattern=__ERRNO, required=True),
        "names": ListSchema(required=True, min_size=1, entry_schema=_VISIBLE),
        "args": ListSchema(entry_schema=_SYSCALL_ARGS_ENTRY)
      }),
      DictSchema(items={
        "action": StringSchema(pattern=__ALLOW, required=True),
        "names": ListSchema(required=True, min_size=1, max_size=1, entry_schema=_VISIBLE),
        "args": ListSchema(entry_schema=_SYSCALL_ARGS_ENTRY, required=True)
      }),
      DictSchema(items={
        "action": StringSchema(pattern=__ALLOW, required=True),
        "names": ListSchema(required=True, min_size=1, entry_schema=_VISIBLE),
      })
    ]))
  }),
  "subject": ListSchema()
})

REFERENCE = DictSchema(items={
  "registry": _VISIBLE_REQ,
  "digest": StringSchema(pattern=__MANIFEST_DIGEST, required=True)
})

DICT = DictSchema(strict=False)
