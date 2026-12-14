import { createRouter, createWebHistory } from "vue-router";
import Home from "./pages/Home.vue";
import Project from "./pages/Project.vue";
import Listing from "./pages/Listing.vue";
import Report from "./pages/Report.vue";

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (_to, _from, saved) => saved || { top: 0 },
  routes: [
    { path: "/", component: Home },
    { path: "/p/:id", component: Project },
    { path: "/l/:id", component: Listing },
    { path: "/r/:id", component: Report },
  ],
});
