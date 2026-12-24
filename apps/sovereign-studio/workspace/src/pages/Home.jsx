import React from 'react';
export default function Home() {
  return <div id="card" className="p-6 bg-zinc-900 rounded-xl space-y-4" data-ast-id="Home-1-2783">
  <div className="flex items-center justify-between" data-ast-id="Home-2-2783">
    <button id="load-workflows-button" onClick={() => fetch('http://127.0.0.1:18765/api/dag/workflows').then(response => response.json()).then(workflows => {
        const select = document.getElementById('wf-select');
        select.innerHTML = '';
        workflows.forEach(workflow => {
          const option = document.createElement('option');
          option.value = workflow.id;
          option.textContent = workflow.name;
          select.appendChild(option);
        });
      })} className="px-4 py-2 bg-zinc-700 text-white rounded-lg" data-ast-id="Home-3-2783">
      Load Workflows
    </button>
    <button id="run-workflow-button" onClick={() => {
        const payload = JSON.parse(document.getElementById('payload-input').value);
        const response = fetch('http://127.0.0.1:18765/api/dag/execute', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            workflow_id: payload.workflow_id,
            payload: payload.payload
          })
        });
        document.getElementById('output').innerHTML = '';
        response.then(response => response.text()).then(text => {
          document.getElementById('output').innerHTML = text;
        });
      }} className="px-4 py-2 bg-orange-500 text-white rounded-lg" data-ast-id="Home-4-2783">
      Run Workflow
    </button>
  </div>
  <textarea id="payload-input" defaultValue='{"url": "https://example.com"}' className="bg-transparent border-0 text-gray-700 placeholder-gray-400 focus:ring-0 focus:border-transparent" data-ast-id="Home-5-2783"></textarea>
</div>;
}