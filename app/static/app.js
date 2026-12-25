const $ = id => document.getElementById(id);
let documentId = null;
async function api(path, options) {
    const res = await fetch(path, options);
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Request could not be completed.');
    return data;
}
function showStatus(message, error = false) {
    $('status').textContent = message;
    $('status').classList.toggle('error', error);
}
$('file').addEventListener('change', () => $('filename').textContent = $('file').files[0]?.name || 'Choose a text-based document');
$('upload').addEventListener('submit', async event => {
    event.preventDefault();
    $('submit-upload').disabled = true;
    $('submit-ask').disabled = true;
    showStatus('Indexing PDF…');
    const body = new FormData(); body.append('file', $('file').files[0]);
    try {
        const old = documentId;
        const data = await api('/api/document', {method:'POST', body});
        documentId = data.document_id;
        if (old) await api('/api/document/' + old, {method:'DELETE'}).catch(() => {});
        $('results').hidden = true;
        showStatus(`${data.passages} passages indexed · ${data.backend}`);
        $('clear').hidden = false;
    } catch (err) { showStatus(err.message, true); }
    finally { $('submit-upload').disabled = false; $('submit-ask').disabled = !documentId; }
});
function citation(page, similarity) {
    const el = document.createElement('span');
    el.className = 'citation';
    el.textContent = `Page ${page}` + (similarity === undefined ? '' : ` · Similarity ${similarity.toFixed(3)}`);
    return el;
}
$('ask').addEventListener('submit', async event => {
    event.preventDefault();
    $('submit-ask').disabled = true;
    $('results').hidden = false;
    $('answer').textContent = 'Searching…';
    $('sources').replaceChildren();
    try {
        const data = await api('/api/ask', {method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify({document_id:documentId,question:$('question').value,top_k:5})});
        $('backend').textContent = data.backend + ' · ' + data.note;
        const answer = $('answer'); answer.replaceChildren();
        if (!data.answer) { answer.textContent = 'No matching passages. Try rephrasing with terms from the document.'; return; }
        const top = document.createElement('div'); top.className = 'top';
        top.append(citation(data.answer_page), document.createTextNode(data.answer)); answer.append(top);
        for (const source of data.sources) {
            const block = document.createElement('div'); block.className='passage';
            block.append(citation(source.page, source.similarity), document.createTextNode(source.text));
            $('sources').append(block);
        }
    } catch(err) { $('answer').textContent = err.message; $('answer').className = 'error'; }
    finally { $('submit-ask').disabled = !documentId; }
});
$('clear').addEventListener('click', async () => {
    await api('/api/document/' + documentId, {method:'DELETE'}).catch(() => {});
    documentId = null; $('clear').hidden = true; $('results').hidden = true; $('submit-ask').disabled = true;
    $('file').value = ''; $('filename').textContent = 'Choose a text-based document'; showStatus('Document removed.');
});
