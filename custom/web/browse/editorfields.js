// Anki's calls for a note (editor_legacy.Editor.loadNote), without one: a note type's fields, empty (editorpage.py).
// Note type 0: what the page keeps by note type (saveSession: which fields are folded) stays free of these.
require("anki/ui").loaded.then(async () => {
  const a = __FIELDS__;
  setFields(a.names, a.names.map(() => ""));
  setIsImageOcclusion(false);
  setNotetypeMeta({id: 0, modTime: 0});
  setCollapsed(a.collapsed);
  setClozeFields(a.cloze);
  setPlainTexts(a.plain);
  setDescriptions(a.hints);
  setFonts(a.fonts);
  triggerChanges();
  await saveNow();
  await Promise.all(require("anki/RichTextInput").instances.map((i) => i.element));
  await saveNow();
  pycmd("kcEditorReady");
});
