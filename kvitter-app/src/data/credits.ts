// Credits shown behind the (i) button. Copied from the project file kvitter/licences.csv.
// Add a row here for every recording the game uses.

export type Credit = { xc: string; recordist: string; licence: string };

export const CREDITS: Credit[] = [
  { xc: "XC705883", recordist: "Sonothèque ADVL (Sébastien Provost)", licence: "CC0 1.0" },
  { xc: "XC707698", recordist: "Sonothèque ADVL (Sébastien Provost)", licence: "CC0 1.0" },
  { xc: "XC705937", recordist: "Sonothèque ADVL", licence: "CC0 1.0" },
  { xc: "XC797481", recordist: "Grégoire Chauvot", licence: "CC0 1.0" },
  { xc: "XC978609", recordist: "Lubomir Wójcicki", licence: "CC BY 4.0" },
  { xc: "XC436939", recordist: "Joost van Bruggen", licence: "CC BY-SA 4.0" },
  { xc: "XC1083488", recordist: "Robert Petersen", licence: "CC BY-SA 4.0" },
  { xc: "XC1156716", recordist: "Pascal Christe", licence: "CC BY-SA 4.0" },
  { xc: "XC249309", recordist: "Zdeněk Vermouzek", licence: "CC BY-SA 4.0" },
  { xc: "XC992326", recordist: "Robert Petersen", licence: "CC BY-SA 4.0" },
];

export const LICENCE_URLS: Record<string, string> = {
  "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
  "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
  "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
};

export function creditFor(xc: string): Credit | undefined {
  return CREDITS.find((c) => c.xc === xc);
}
