// Test
let pushChangesData = [
  {file: "New folder (2)\\New folder\\New Text Document.txt", status: "Modified"}
];
let currentPushPath = "New folder (2)/";

const currentItems = {};
pushChangesData.forEach(c => {
    const normalizedFile = c.file.replace(/\\/g, '/');
    if (normalizedFile.startsWith(currentPushPath)) {
        const relativePath = normalizedFile.substring(currentPushPath.length);
        const parts = relativePath.split('/');
        if (parts[0] === '') return;
        
        const itemName = parts[0];
        if (parts.length === 1) {
            currentItems[itemName] = { type: 'file', change: c };
        } else {
            if (!currentItems[itemName]) {
                currentItems[itemName] = { type: 'folder', name: itemName };
            }
        }
    }
});
console.log(currentItems);
