"""Where a slide keeps its text."""


def text_frames(shapes):
    """Every text frame in shapes, in order, including those in groups and table cells."""
    from pptx.shapes.group import GroupShape

    for shape in shapes:
        if isinstance(shape, GroupShape):
            yield from text_frames(shape.shapes)
        elif shape.has_table:
            yield from (cell.text_frame for row in shape.table.rows for cell in row.cells)
        elif shape.has_text_frame:
            yield shape.text_frame
