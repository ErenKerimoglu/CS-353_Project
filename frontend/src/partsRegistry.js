// Collects the pages of all five parts. Nobody needs to edit this file:
// add your pages to `routes` and your menu entries to `navItems` in src/parts/<x>/routes.jsx.
import * as a from "./parts/a/routes";
import * as b from "./parts/b/routes";
import * as c from "./parts/c/routes";
import * as d from "./parts/d/routes";
import * as e from "./parts/e/routes";

const parts = [a, b, c, d, e];
export const allRoutes = parts.flatMap((p) => p.routes ?? []);
export const allNavItems = parts.flatMap((p) => p.navItems ?? []);
