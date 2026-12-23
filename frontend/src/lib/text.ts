/** "1 100" written with a narrow space becomes "1,100", which is also spoken correctly. */
export const tidyNumbers = (text: string) => text.replace(/(\d)[\u00a0\u2009\u202f](?=\d{3}(?!\d))/g, '$1,')
