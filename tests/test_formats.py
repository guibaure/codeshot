import json
import xml.etree.ElementTree as ET

from codeshot.filters import IgnoreFilter
from codeshot.flattener import flatten_project
from codeshot.formats import JsonFormatter, XmlFormatter


def test_json_formatter_includes_schema_version(tmp_path):
    project_dir = tmp_path / "json_project"
    project_dir.mkdir()
    (project_dir / "app.py").write_text("print('hello')\n", encoding="utf-8")

    output_file = tmp_path / "output.json"

    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=JsonFormatter(),
    )

    document = json.loads(output_file.read_text(encoding="utf-8"))

    assert document["schema_version"] == 1
    assert document["project"] == "json_project"
    assert document["entries"][0]["type"] == "file"


def test_xml_formatter_outputs_parseable_xml(tmp_path):
    project_dir = tmp_path / "xml_project"
    project_dir.mkdir()
    (project_dir / "app.py").write_text("print('hello')\n", encoding="utf-8")

    output_file = tmp_path / "output.xml"

    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=XmlFormatter(),
    )

    root = ET.parse(output_file).getroot()
    file_element = root.find("file")

    assert root.tag == "project"
    assert root.attrib["name"] == "xml_project"
    assert root.attrib["schema_version"] == "1"
    assert file_element is not None
    assert file_element.attrib["path"] == "app.py"
    assert file_element.text == "print('hello')\n"


def test_xml_formatter_escapes_attributes_and_text(tmp_path):
    project_dir = tmp_path / "xml & project"
    project_dir.mkdir()
    special_dir = project_dir / "src & docs"
    special_dir.mkdir()
    content = "a < b & c > d\ncontains ]]>\n"
    (special_dir / "app & main.py").write_text(content, encoding="utf-8")

    output_file = tmp_path / "output.xml"

    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=XmlFormatter(),
    )

    root = ET.parse(output_file).getroot()
    file_element = root.find("file")

    assert root.attrib["name"] == "xml & project"
    assert file_element is not None
    assert file_element.attrib["path"] == "src & docs/app & main.py"
    assert file_element.text == content
