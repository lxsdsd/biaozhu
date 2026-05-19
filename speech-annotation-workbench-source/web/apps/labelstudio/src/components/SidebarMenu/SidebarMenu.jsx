import React from "react";
import { useTranslation } from "react-i18next";
import { cn } from "../../utils/bem";
import { Menu } from "../Menu/Menu";
import "./SidebarMenu.styl";

export const SidebarMenu = ({ children, menu, path, menuItems }) => {
  const { t } = useTranslation();
  const rootClass = cn("sidebar-menu");

  // 翻译菜单项
  const translatedMenuItems = menuItems?.map(item => {
    if (typeof item === "object" && item.menuItem) {
      return {
        ...item,
        menuItem: item.menuItemKey ? t(item.menuItemKey) : item.menuItem,
        title: item.titleKey ? t(item.titleKey) : item.title,
      };
    }
    return item;
  });

  return (
    <div className={rootClass}>
      {translatedMenuItems && translatedMenuItems.length > 1 ? (
        <div className={rootClass.elem("navigation")}>
          <Menu>{Menu.Builder(path, translatedMenuItems)}</Menu>
        </div>
      ) : null}
      <div className={rootClass.elem("content")}>{children}</div>
    </div>
  );
};
