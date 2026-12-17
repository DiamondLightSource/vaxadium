"""Reading and writing configurator models as TOML files.

Writing produces a documented file: every field is preceded by its description
as a comment, and fields without a value are written as commented-out examples
so the file doubles as a template.
"""

import textwrap
import tomllib
from pathlib import Path
from typing import (
    AbstractSet,
    List,
    Optional,
    Type,
    TypeVar,
    Union,
    get_args,
    get_origin,
)

import tomlkit
from pydantic import BaseModel

M = TypeVar("M", bound=BaseModel)
PathLike = Union[str, Path]

_WIDTH = 88
_NONE_TYPE = type(None)

HEADER = (
    "Lines starting with # are comments. Settings that are commented out show an"
    " example value: uncomment and edit them to use them."
)


# reading


def loads(text: str, model: Type[M], base_dir: Optional[PathLike] = None) -> M:
    """Parse TOML ``text`` into ``model``.

    If ``base_dir`` is given, relative paths in the file are taken as relative
    to it, otherwise they are left as they are.
    """
    data = tomllib.loads(text)
    context = {"base_dir": Path(base_dir)} if base_dir is not None else None
    return model.model_validate(data, context=context)


def load(filepath: PathLike, model: Type[M]) -> M:
    """Read a TOML file into ``model``. Relative paths in the file are taken as
    relative to the directory containing the file."""
    filepath = Path(filepath).expanduser()
    text = filepath.read_text(encoding="utf-8")
    return loads(text, model, base_dir=filepath.parent.absolute())


# writing


def dumps(
    model: BaseModel,
    header: Optional[str] = HEADER,
    schema: Optional[str] = None,
    exclude: AbstractSet[str] = frozenset(),
) -> str:
    """Render ``model`` as a documented TOML string.

    ``schema`` is the path (relative to the file) or url of a JSON schema for
    editors to use; it is written as a ``#:schema`` line at the top.
    ``exclude`` names top level fields not to write.
    """
    lines: List[str] = []
    if schema:
        lines.append(f"#:schema {schema}")
    if header:
        lines += _comment(header)
    _render(model, "", lines, exclude=exclude)
    return "\n".join(lines).strip("\n") + "\n"


def dump(
    model: BaseModel,
    filepath: PathLike,
    overwrite: bool = False,
    header: Optional[str] = HEADER,
    schema: Optional[str] = None,
    exclude: AbstractSet[str] = frozenset(),
) -> Path:
    """Write ``model`` to a documented TOML file and return its path"""
    filepath = Path(filepath).expanduser()
    if filepath.exists() and not overwrite:
        raise FileExistsError(f"{filepath} already exists")
    text = dumps(model, header=header, schema=schema, exclude=exclude)
    filepath.write_text(text, encoding="utf-8")
    return filepath


def _comment(text: str) -> List[str]:
    lines = []
    for paragraph in text.splitlines():
        lines += textwrap.wrap(paragraph, _WIDTH - 2) or [""]
    return [f"# {line}".rstrip() for line in lines]


def _fmt(value) -> str:
    if isinstance(value, tuple):
        value = list(value)
    if isinstance(value, dict):
        # inline, so a mapping field can sit among the other keys
        table = tomlkit.inline_table()
        table.update(value)
        return table.as_string()
    return tomlkit.item(value).as_string()


def _model_type(annotation) -> Optional[Type[BaseModel]]:
    """The model class in ``Model`` or ``Optional[Model]``, else None"""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    if get_origin(annotation) is Union:
        args = [a for a in get_args(annotation) if a is not _NONE_TYPE]
        if len(args) == 1:
            return _model_type(args[0])
    return None


def _list_model_type(annotation) -> Optional[Type[BaseModel]]:
    """The model class in ``List[Model]``, else None"""
    if get_origin(annotation) is list:
        args = get_args(annotation)
        if len(args) == 1:
            return _model_type(args[0])
    return None


def _render(
    model: BaseModel,
    header: str,
    lines: List[str],
    *,
    array: bool = False,
    documented: bool = True,
    only_set: bool = False,
    description: Optional[str] = None,
    exclude: AbstractSet[str] = frozenset(),
) -> None:
    """Append the TOML for ``model`` to ``lines``.

    ``documented`` adds field descriptions and commented-out examples for fields
    without a value. ``only_set`` writes only the fields that were explicitly
    set, which is what keeps partial overrides partial.
    """
    if header:
        lines.append("")
        if documented and description:
            lines += _comment(description)
        lines.append(f"[[{header}]]" if array else f"[{header}]")

    fields = type(model).model_fields
    names = [
        n
        for n in fields
        if n not in exclude and (not only_set or n in model.model_fields_set)
    ]
    dumped = model.model_dump(mode="json")

    def is_table(name):
        annotation = fields[name].annotation
        return bool(_model_type(annotation) or _list_model_type(annotation))

    # TOML needs a table's own keys written before any of its sub-tables
    for name in (n for n in names if not is_table(n)):
        info, value = fields[name], dumped[name]
        if documented and info.description:
            lines += _comment(info.description)
        if value is not None and value != []:
            lines.append(f"{name} = {_fmt(value)}")
        elif documented:
            example = f" {_fmt(info.examples[0])}" if info.examples else ""
            lines.append(f"# {name} ={example}")

    for name in (n for n in names if is_table(n)):
        info, value = fields[name], getattr(model, name)
        sub = f"{header}.{name}" if header else name
        is_list = _list_model_type(info.annotation) is not None
        kwargs = dict(documented=documented, description=info.description)
        if isinstance(value, BaseModel):
            # a sub-table that defaults to None is an override: write only the
            # fields that were set, so the rest are still inherited when read back
            partial = only_set or info.default is None
            _render(value, sub, lines, only_set=partial, **kwargs)
        elif value:
            for item in value:
                _render(item, sub, lines, array=True, only_set=only_set, **kwargs)
        elif documented:
            _render_commented_example(info, sub, is_list, lines)


def _render_commented_example(info, header: str, array: bool, lines: List[str]):
    lines.append("")
    if info.description:
        lines += _comment(info.description)
    example = info.examples[0] if info.examples else None
    if not isinstance(example, BaseModel):
        lines.append(f"# [[{header}]]" if array else f"# [{header}]")
        return
    example_lines: List[str] = []
    _render(
        example, header, example_lines, array=array, documented=False, only_set=True
    )
    lines += [f"# {line}" if line else "#" for line in example_lines[1:]]
