import i18n from "../../i18n";
import type { Tip } from "./types";

const t = (key: string, fallback: string) => i18n.t(key, fallback);

export const TipsCollection: Record<string, Tip[]> = {
  projectCreation: [
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.pc_workspaces", "It's easier to find the projects when you organize them into workspaces using Label Studio Enterprise."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/manage_projects#Create-workspaces-to-organize-projects",
        params: { experiment: "project_creation_tip", treatment: "find_and_manage_projects" },
      },
    },
    {
      title: t("tips.unlock_access", "Unlock faster access provisioning"),
      content: t("tips.pc_assign_staff", "Streamline assigning staff to multiple projects by assigning them to workspaces in Label Studio Enterprise."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/manage_projects#Add-or-remove-members-to-a-workspace",
        params: { experiment: "project_creation_tip", treatment: "faster_provisioning" },
      },
    },
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.pc_annotator_dashboard", "In the Enterprise platform, admins can view annotator performance dashboards to optimize resource allocation, improve team management, and inform compensation."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/dashboard_annotator",
        params: { experiment: "project_creation_tip", treatment: "annotator_dashboard" },
      },
    },
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.pc_access_control", "You can control access to specific projects and workspaces for internal team members and external annotators using Label Studio Enterprise."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/manage_users#Roles-in-Label-Studio-Enterprise",
        params: { experiment: "project_creation_tip", treatment: "access_to_projects" },
      },
    },
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.pc_templates", "You can use or modify dozens or templates to configure your labeling UI, or create a custom configuration from scratch using simple XML-like tag."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://labelstud.io/guide/setup",
        params: { experiment: "project_creation_tip", treatment: "templates" },
      },
    },
    {
      title: t("tips.labeling_genai", "Labeling for GenAI"),
      content: t("tips.pc_genai_templates", "Label Studio has templates available for supervised LLM fine-tuning, RAG retrieval ranking, RLHF, chatbot evaluation, and more."),
      closable: true,
      link: {
        label: t("tips.explore_templates", "Explore templates"),
        url: "https://labelstud.io/templates/gallery_generative_ai",
        params: { experiment: "project_creation_tip", treatment: "genai_templates" },
      },
    },
  ],
  organizationPage: [
    {
      title: t("tips.team_growing", "It looks like your team is growing!"),
      content: t("tips.op_assign_roles", "Assign roles to your team using Label Studio Enterprise and control access to sensitive data at the project and workspace levels."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/manage_users#Roles-in-Label-Studio-Enterprise",
        params: { experiment: "organization_page_tip", treatment: "team_growing" },
      },
    },
    {
      title: t("tips.simplify_sso", "Want to simplify and secure logging in?"),
      content: t("tips.op_enable_sso", "Enable Single Sign-On for your team using SAML, SCIM2 or LDAP with Label Studio Enterprise."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/auth_setup",
        params: { experiment: "organization_page_tip", treatment: "enable_sso" },
      },
    },
    {
      title: t("tips.source_data", "Source data faster"),
      content: t("tips.op_data_discovery", "Use semantic search, similarity search, and filters to curate optimal datasets and automatically assign labeling tasks in the Enterprise platform."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/dataset_overview",
        params: { experiment: "organization_page_tip", treatment: "data_discovery" },
      },
    },
    {
      title: t("tips.automate_distribution", "Want to automate task distribution?"),
      content: t("tips.op_task_rules", "Create rules, automate how tasks are distributed to annotators, and only show tasks assigned to each annotator in their view.and control task visibility for each annotator."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/setup_project#Set-up-annotation-settings-for-your-project",
        params: { experiment: "organization_page_tip", treatment: "automate_distribution" },
      },
    },
    {
      title: t("tips.share_knowledge", "Share knowledge with the community"),
      content: t("tips.op_join_slack", "Have questions or a tip to share with other Label Studio users? Join the community slack channel for the latest updates."),
      closable: true,
      link: {
        label: t("tips.join_community", "Join the community"),
        url: "https://label-studio.slack.com",
        params: { experiment: "organization_page_tip", treatment: "share_knowledge" },
      },
    },
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.op_integrations", "Label Studio supports multiple points of integration with cloud storage, machine learning models, and popular tools to automate your machine learning pipeline."),
      closable: true,
      link: {
        label: t("tips.check_integrations", "Check out the integrations directory"),
        url: "https://labelstud.io/integrations/",
        params: { experiment: "organization_page_tip", treatment: "integration_points" },
      },
    },
  ],
  projectSettings: [
    {
      title: t("tips.auto_labeling", "Save time with Auto-Labeling"),
      content: t("tips.ps_auto_label", "Use automation to instantly label large-scale datasets without sacrificing quality in the Enterprise platform."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/prompts_overview#Auto-labeling-with-Prompts",
        params: { experiment: "project_settings_tip", treatment: "auto_labeling" },
      },
    },
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.ps_quality", "You can increase the quality of your labeled data with reviewer workflows and task agreement scores using Label Studio Enterprise."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://docs.humansignal.com/guide/quality",
        params: { experiment: "project_settings_tip", treatment: "quality_and_agreement" },
      },
    },
    {
      title: t("tips.evaluate_genai", "Evaluate GenAI models"),
      content: t("tips.ps_evals", "Combine automation plus human supervision to evaluate and ensure LLM quality in the Enterprise platform."),
      closable: true,
    },
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.ps_enterprise_cloud", "You can save time managing infrastructure and upgrades, plus access more features for automation, quality, and team management, by using the Enterprise cloud service."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://humansignal.com/platform/",
        params: { experiment: "project_settings_tip", treatment: "infrastructure_and_upgrades" },
      },
    },
    {
      title: t("tips.did_you_know", "Did you know?"),
      content: t("tips.ps_ml_backend", "You can connect ML models using the backend SDK to save time with pre-labeling or active learning."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://labelstud.io/guide/ml",
        params: { experiment: "project_settings_tip", treatment: "connect_ml_models" },
      },
    },
    {
      title: t("tips.faster_image", "Faster image labeling"),
      content: t("tips.ps_two_clicks", "You can add a rectangle or an ellipse to your image with just two clicks, or double click to create a polygon, rectangle, or ellipse."),
      closable: true,
      link: {
        label: t("tips.learn_more", "Learn more"),
        url: "https://labelstud.io/guide/labeling#Faster-image-labeling",
        params: { experiment: "project_settings_tip", treatment: "two_clicks" },
      },
    },
  ],
};
