const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + __dirname + '/moe_article_embedded.html', {waitUntil:'networkidle'});
  await p.pdf({path: 'moe_article.pdf', format:'A4', printBackground:true});
  await b.close();
  console.log('pdf written');
})();
