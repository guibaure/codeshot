import pytest
from pathlib import Path
from codeshot.flattener import flatten_project
from codeshot.formats import XmlFormatter
from codeshot.filters import IgnoreFilter

def test_xml_formatter(tmp_path):
    # Setup
    project_dir = tmp_path / "xml_project"
    project_dir.mkdir()
    
    (project_dir / "app.py").write_text("print('hello')\n", encoding="utf-8")
    
    output_file = tmp_path / "output.xml"
    ignore_filter = IgnoreFilter(project_dir, [])

    # Execution
    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=ignore_filter,
        formatter=XmlFormatter(),
    )
    
    # Validation
    content = output_file.read_text(encoding="utf-8")
    
    assert '<?xml version="1.0" encoding="UTF-8"?>' in content
    assert '<project name="xml_project">' in content
    assert '<file path="app.py"' in content
    assert '<![CDATA[\nprint(\'hello\')\n]]>' in content
    assert '</project>' in content
