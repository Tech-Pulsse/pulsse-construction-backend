from django.urls import reverse

from apps.cameras.models import Camera
from apps.organizations.models import Branch, Section

from .test_brand_branch import BrandBranchTestCase


class SectionTests(BrandBranchTestCase):
    def setUp(self):
        super().setUp()
        self.branch = Branch.objects.create(organization=self.org, name='Site')
        self.url = reverse('section-list', args=[self.org.id])

    def detail_url(self, section):
        return reverse('section-detail', args=[self.org.id, section.uuid])

    def test_create_list_filter(self):
        response = self.client.post(self.url, {'name': 'Tower A', 'branch': str(self.branch.uuid)})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['branch_name'], 'Site')
        self.assertEqual(response.data['camera_count'], 0)
        other = Branch.objects.create(organization=self.org, name='Site 2')
        Section.objects.create(branch=other, name='Yard')
        self.assertEqual(self.client.get(self.url).data['count'], 2)
        only = self.client.get(self.url, {'branch': str(self.branch.uuid)}).data
        self.assertEqual([s['name'] for s in only['results']], ['Tower A'])

    def test_name_unique_per_branch_only(self):
        Section.objects.create(branch=self.branch, name='Tower A')
        response = self.client.post(self.url, {'name': 'tower a', 'branch': str(self.branch.uuid)})
        self.assertIn('name', response.data['errors'])
        other = Branch.objects.create(organization=self.org, name='Site 2')
        self.assertEqual(self.client.post(self.url, {'name': 'Tower A', 'branch': str(other.uuid)}).status_code, 201)

    def test_branch_of_another_organization_is_refused(self):
        foreign = Branch.objects.create(organization=self.other_org, name='Theirs')
        response = self.client.post(self.url, {'name': 'S', 'branch': str(foreign.uuid)})
        self.assertIn('branch', response.data['errors'])

    def test_cannot_move_to_another_branch(self):
        section = Section.objects.create(branch=self.branch, name='S')
        other = Branch.objects.create(organization=self.org, name='Site 2')
        response = self.client.patch(self.detail_url(section), {'branch': str(other.uuid)})
        self.assertIn('branch', response.data['errors'])
        self.assertEqual(self.client.patch(self.detail_url(section), {'name': 'S2'}).status_code, 200)

    def test_delete_keeps_cameras_on_the_branch(self):
        section = Section.objects.create(branch=self.branch, name='S')
        camera = Camera.objects.create(branch=self.branch, section=section, name='Cam')
        self.assertEqual(self.client.delete(self.detail_url(section)).status_code, 204)
        camera.refresh_from_db()
        self.assertIsNone(camera.section)

    def test_another_organizations_section_is_404(self):
        foreign = Section.objects.create(branch=Branch.objects.create(organization=self.other_org, name='T'), name='S')
        self.assertEqual(self.client.get(reverse('section-detail', args=[self.org.id, foreign.uuid])).status_code, 404)

    def test_viewer_reads_admin_changes(self):
        section = Section.objects.create(branch=self.branch, name='S')
        self.as_user(self.viewer)
        self.assertEqual(self.client.get(self.detail_url(section)).status_code, 200)
        self.assertEqual(self.client.patch(self.detail_url(section), {'name': 'X'}).status_code, 403)
        self.as_user(self.admin)
        self.assertEqual(self.client.delete(self.detail_url(section)).status_code, 204)

    def test_branch_with_cameras_cannot_be_deleted(self):
        Camera.objects.create(branch=self.branch, name='Cam')
        response = self.client.delete(reverse('branch-detail', args=[self.org.id, self.branch.uuid]))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data['code'], 'conflict')
