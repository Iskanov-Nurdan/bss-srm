import { apiLogin, api, sleep } from "./lib.mjs";
const d = await apiLogin("director@corp.kg");
const docs = await api(d, "GET", "/documents/?page_size=100");
console.log(docs.data.count, docs.data.results.map(x=>`${x.title}|${x.category.code}|${x.confidentiality}|${x.current_version?.mime_type}`).join("\n"));
await sleep(7000);
const e = await apiLogin("emp1.it@corp.kg");
const ed = await api(e, "GET", "/documents/?page_size=100");
console.log("emp1.it sees", ed.data.count, ed.data.results.map(x=>x.title+"|"+x.confidentiality).join("; "));
console.log("orgs", JSON.stringify((await api(e,"GET","/auth/me/")).data.permissions));
